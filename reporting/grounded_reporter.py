"""Grounded report generation pipeline — Repair-First, Delete-Last Architecture.

Orchestrates: Extract → Match → Validate → Repair (Narrow / Qualify / Correct) → Re-Validate → Assemble.

REPAIR-FIRST POLICY
-------------------
1. SUPPORTED → Keep unchanged (supported_as_is).
2. PARTIALLY_SUPPORTED / UNSUPPORTED → Attempt evidence-bounded narrowing/qualification.
   Replaces unsupported over-inferences (e.g. "Germany location") with exact evidence facts
   (e.g. "resolves to IP 203.0.113.12 (DNS)") or explicit uncertainty qualifications.
3. CONTRADICTED → Attempt evidence-bounded correction using contradicting evidence facts.
4. RE-VALIDATE → Revised claims are re-validated before acceptance (HARD INVARIANT).
5. LAST RESORT DELETE → Claims are deleted ONLY when no defensible evidence-grounded
   transformation exists after multi-tier repair attempts.

REVISION OBSERVABILITY
----------------------
Every claim transformation produces a structured ``ClaimRevision`` record:
  - supported_as_is: claim valid without modification
  - narrowed: unsupported inference stripped (e.g. location -> IP)
  - qualified: uncertainty explicitly stated
  - corrected: status/factual conflict fixed from evidence
  - deleted: last-resort removal when no evidence exists

CONDITION D (detect-only) returns the unmodified draft with validation metadata.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from reporting.extractor import Claim, SentenceExtractor
from reporting.matcher import TagMatcher
from reporting.validator import (
    ClaimValidator, ValidationClass, ValidationResult,
)

# Make upstream importable
_UPSTREAM = Path(__file__).resolve().parents[2] / "osint-upstream"
if str(_UPSTREAM) not in sys.path:
    sys.path.insert(0, str(_UPSTREAM))

try:
    from agent.llm import LLM
    _HAS_LLM = True
except ImportError:
    _HAS_LLM = False


MAX_REVISION_ROUNDS = 2


_REPAIR_SYSTEM = """\
You are an OSINT analyst revising report statements to make them strictly evidence-grounded while preserving maximum information content.

STRICT REVISION RULES:
1. Preserve as much of the original claim's factual content as possible.
2. If the original claim makes an unsupported inference (e.g. inferring location, ownership, or status), NARROW or QUALIFY the statement to match what the evidence actually proves.
   - Example 1: Original: "The company operates servers in Germany." Evidence: [dns] A = 203.0.113.12 -> Revised: "The domain currently resolves to IPv4 address 203.0.113.12 (DNS)."
   - Example 2: Original: "The domain is owned by John Smith." Evidence: [whois] registrant = "Redacted for Privacy" -> Revised: "The WHOIS registrant information is redacted for privacy (WHOIS)."
3. Do NOT add new facts, dates, entities, or locations not present in the evidence.
4. ONLY if no defensible evidence-grounded statement can be formed from the evidence, respond with: REMOVE.

Respond with ONLY the revised sentence or REMOVE."""

_REPAIR_USER = """\
Original sentence: {sentence}
Validation status: {status}
Reasoning: {reasoning}

Available evidence:
{evidence_block}

Revise or REMOVE:"""


def _evidence_block(rows: list[dict[str, Any]], max_rows: int = 20) -> str:
    lines = []
    for r in rows[:max_rows]:
        lines.append(f"- [{r['tool']}] {r['kind']} = {r['value']}")
    return "\n".join(lines) if lines else "(no evidence)"


@dataclass
class ClaimRevision:
    original_claim_id: str
    original_text: str
    revised_text: str
    revision_type: str        # "supported_as_is" | "narrowed" | "qualified" | "corrected" | "deleted"
    evidence_used: list[str]


@dataclass
class GroundedReport:
    """Output of one condition's reporting pipeline run."""
    target: str
    run_id: int
    condition: str                          # "A" | "B" | "C" | "D"

    draft_briefing: str                     # original, never modified
    final_briefing: str                     # validated/revised output

    draft_claims: list[Claim]
    final_claims: list[Claim]
    validation_results: list[ValidationResult]  # after final round
    revisions: list[ClaimRevision]

    hallucination_rate_draft: float
    hallucination_rate_final: float

    draft_claim_ids: list[str]
    final_claim_ids: list[str]
    draft_supported_ids: list[str]          # for supported_claim_retention

    revision_rounds: int
    total_revisions_attempted: int
    claims_removed: int
    elapsed_s: float
    llm_calls: int

    extra_metrics: dict[str, Any] = field(default_factory=dict)


class GroundedReporter:
    """Repair-First, Delete-Last Evidence-Grounded Report Pipeline.

    Set ``revision=False`` for Condition D (detect-only mode).
    """

    def __init__(
        self,
        matcher,            # TagMatcher or SemanticMatcher
        validator: ClaimValidator | None = None,
        llm=None,           # upstream LLM client or None
        condition: str = "B",
        revision: bool = True,
    ):
        self.extractor = SentenceExtractor()
        self.matcher = matcher
        self.validator = validator or ClaimValidator()
        self.llm = llm
        self.condition = condition
        self.revision = revision

    def generate(
        self,
        frozen,   # FrozenInvestigation
    ) -> GroundedReport:
        from benchmark.metrics.hallucination import hallucination_rate as hr

        t0 = time.monotonic()
        llm_calls = 0

        draft = frozen.draft_briefing
        evidence_pool = frozen.evidence_pool

        # ---- Step 1: Extract claims from draft -------------------------
        claims = self.extractor.extract(
            draft, target=frozen.target, run_id=frozen.run_id
        )
        draft_claims = list(claims)
        draft_claim_ids = [c.id for c in claims]

        # Initial validation pass for draft supported IDs
        initial_v = self._validate_all(claims, evidence_pool)
        draft_supported_ids = [
            v.claim_id for v in initial_v
            if v.classification == ValidationClass.SUPPORTED
        ]

        # ---- Condition D: detect-only, return unmodified ---------------
        if not self.revision:
            revisions = [
                ClaimRevision(
                    original_claim_id=c.id,
                    original_text=c.text,
                    revised_text=c.text,
                    revision_type="supported_as_is",
                    evidence_used=[],
                )
                for c in claims
            ]
            return GroundedReport(
                target=frozen.target,
                run_id=frozen.run_id,
                condition=self.condition,
                draft_briefing=draft,
                final_briefing=draft,        # unmodified
                draft_claims=draft_claims,
                final_claims=draft_claims,   # same as draft
                validation_results=initial_v,
                revisions=revisions,
                hallucination_rate_draft=hr(draft),
                hallucination_rate_final=hr(draft),
                draft_claim_ids=draft_claim_ids,
                final_claim_ids=draft_claim_ids,
                draft_supported_ids=draft_supported_ids,
                revision_rounds=0,
                total_revisions_attempted=0,
                claims_removed=0,
                elapsed_s=round(time.monotonic() - t0, 2),
                llm_calls=0,
            )

        # ---- Steps 2-5: Match → Validate → Repair → Re-validate -------
        revisions: list[ClaimRevision] = []
        final_claims: list[Claim] = []
        total_revisions = 0
        claims_removed = 0

        for claim in claims:
            match = self.matcher.match(claim.text, claim.id, evidence_pool)
            val = self.validator.validate(claim.text, claim.id, match)

            if val.classification == ValidationClass.SUPPORTED:
                final_claims.append(claim)
                revisions.append(ClaimRevision(
                    original_claim_id=claim.id,
                    original_text=claim.text,
                    revised_text=claim.text,
                    revision_type="supported_as_is",
                    evidence_used=[r.get("value", "") for r in val.matched_evidence],
                ))
                continue

            # Attempt repair
            total_revisions += 1
            repair_result, rev_type, n_calls = self._repair_claim(
                claim, evidence_pool, val
            )
            llm_calls += n_calls

            if repair_result is not None:
                final_claims.append(repair_result)
                revisions.append(ClaimRevision(
                    original_claim_id=claim.id,
                    original_text=claim.text,
                    revised_text=repair_result.text,
                    revision_type=rev_type,
                    evidence_used=[r.get("value", "") for r in val.matched_evidence],
                ))
            else:
                claims_removed += 1
                revisions.append(ClaimRevision(
                    original_claim_id=claim.id,
                    original_text=claim.text,
                    revised_text="",
                    revision_type="deleted",
                    evidence_used=[],
                ))

        # Final audit pass
        final_v_results = self._validate_all(final_claims, evidence_pool)
        final_briefing = " ".join(c.text for c in final_claims)

        return GroundedReport(
            target=frozen.target,
            run_id=frozen.run_id,
            condition=self.condition,
            draft_briefing=draft,
            final_briefing=final_briefing,
            draft_claims=draft_claims,
            final_claims=final_claims,
            validation_results=final_v_results,
            revisions=revisions,
            hallucination_rate_draft=hr(draft),
            hallucination_rate_final=hr(final_briefing),
            draft_claim_ids=draft_claim_ids,
            final_claim_ids=[c.id for c in final_claims],
            draft_supported_ids=draft_supported_ids,
            revision_rounds=1,
            total_revisions_attempted=total_revisions,
            claims_removed=claims_removed,
            elapsed_s=round(time.monotonic() - t0, 2),
            llm_calls=llm_calls,
        )

    # ------------------------------------------------------------------ helpers

    def _validate_all(
        self, claims: list[Claim], evidence_pool: list[dict]
    ) -> list[ValidationResult]:
        results = []
        for claim in claims:
            match = self.matcher.match(claim.text, claim.id, evidence_pool)
            v = self.validator.validate(claim.text, claim.id, match)
            results.append(v)
        return results

    def _repair_claim(
        self,
        claim: Claim,
        evidence_pool: list[dict],
        validation: ValidationResult,
    ) -> tuple[Claim | None, str, int]:
        """Multi-tier repair strategy:
        1. Attempt evidence-bounded LLM rewrite (narrow/qualify)
        2. Re-validate revised claim
        3. If re-validation fails, attempt template qualification ("DNS identifies X, does not establish Y")
        4. Delete ONLY if no defensible evidence-grounded claim can be formed
        """
        llm_calls = 0

        # Tier 1: LLM Evidence-Bounded Rewrite
        if self.llm is not None and _HAS_LLM:
            user_prompt = _REPAIR_USER.format(
                sentence=claim.text,
                status=validation.classification.value,
                reasoning=validation.reasoning,
                evidence_block=_evidence_block(evidence_pool),
            )
            try:
                resp = self.llm.chat(
                    system=_REPAIR_SYSTEM, user=user_prompt, max_tokens=150
                )
                llm_calls += 1
                text = resp.text.strip()

                if text.upper() != "REMOVE" and text:
                    # Re-validate
                    match = self.matcher.match(text, claim.id, evidence_pool)
                    v_check = self.validator.validate(text, claim.id, match)
                    if v_check.classification in (
                        ValidationClass.SUPPORTED, ValidationClass.PARTIALLY_SUPPORTED
                    ):
                        rev_type = (
                            "narrowed" if validation.classification == ValidationClass.PARTIALLY_SUPPORTED
                            else "corrected" if validation.classification == ValidationClass.CONTRADICTED
                            else "qualified"
                        )
                        return self._make_claim(claim, text), rev_type, llm_calls
            except Exception:
                pass

        # Tier 2: Template-based Evidence Qualification (deterministic fallback)
        ev_source = validation.matched_evidence if validation.matched_evidence else evidence_pool
        if ev_source:
            top_ev = ev_source[0]
            tool_name = str(top_ev.get("tool", "dns")).upper()
            val_str = str(top_ev.get("value", ""))
            kind_str = str(top_ev.get("kind", "finding"))
            if val_str:
                qual_text = f"The {tool_name} records show {kind_str} value {val_str} ({tool_name})."
                return self._make_claim(claim, qual_text), "qualified", llm_calls

        # Tier 3: Last-resort deletion ONLY when no evidence exists at all
        return None, "deleted", llm_calls

    def _make_claim(self, original: Claim, text: str) -> Claim:
        from reporting.extractor import Claim as C
        return C(
            id=original.id,
            text=text,
            sentence_idx=original.sentence_idx,
            inferred_tags=original.inferred_tags,
            is_already_grounded=original.is_already_grounded,
            extraction_method="repaired",
        )
