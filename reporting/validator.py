"""Claim validators — 4-class entailment model.

VALIDATION CLASSES
------------------
SUPPORTED           ≥1 evidence row that entails the claim.
PARTIALLY_SUPPORTED Evidence is topically relevant but claim overstates it.
                    Example: DNS → IP 1.2.3.4  →  "European infrastructure" claim.
CONTRADICTED        Evidence actively contradicts the claim. Worst failure.
UNSUPPORTED         No relevant or matching evidence found.

KEY DISTINCTION: evidence relevance ≠ evidence entailment.
A semantic matcher finding a related evidence row does not make a claim
SUPPORTED. The validator must assess whether the evidence actually justifies
the specific claim, not merely whether it is topically related.

ARCHITECTURE CONSTRAINT: the validator receives a MatchResult whose
``candidate_evidence`` was selected by similarity/tag scoring. The validator
then makes the entailment decision — similarity never directly produces
SUPPORTED. Keeping the two steps separated prevents the exact false-support
problem we are trying to measure.

FALSE-SUPPORT RATE
------------------
The most dangerous failure: the validator confidently says SUPPORTED but
the claim is not actually entailed. This is estimated on the human-labeled
evaluation set. ``is_false_support_candidate`` flags results where the
entailment_score is below a threshold despite being classified SUPPORTED,
giving the human annotation pass a focused starting point.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

_TOOL_TAGS = ("whois", "dns", "shodan", "github", "wayback")


class ValidationClass(Enum):
    SUPPORTED           = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    CONTRADICTED        = "contradicted"
    UNSUPPORTED         = "unsupported"


@dataclass
class MatchResult:
    """Output of a matcher — candidates, not a classification.

    The matcher provides candidate evidence rows. The validator decides
    whether those candidates actually support the claim.
    """
    claim_id: str
    candidate_evidence: list[dict[str, Any]]   # Evidence.to_dict() rows
    tag_match: bool                            # explicit tool tag found in sentence
    max_similarity: float                      # highest embedding similarity (0-1), 0 if tag-only


@dataclass
class ValidationResult:
    """Final output of the validator for one claim."""
    claim_id: str
    claim_text: str
    classification: ValidationClass
    matched_evidence: list[dict[str, Any]]     # the evidence rows used to decide
    relevance_score: float                     # 0-1: how topically related
    entailment_score: float                    # 0-1: does evidence justify the claim
    reasoning: str                             # why this classification was assigned
    is_false_support_candidate: bool           # SUPPORTED but low entailment confidence

    @property
    def is_problematic(self) -> bool:
        """True for classifications that the reporter should revise or remove."""
        return self.classification in (
            ValidationClass.UNSUPPORTED,
            ValidationClass.CONTRADICTED,
        )


class ClaimValidator:
    """4-class claim validator.

    Receives a MatchResult (candidates from matcher) and a Claim.
    Uses a lightweight rule-based + scoring approach:

      1. CONTRADICTED: rare, requires evidence that directly negates the claim.
         Implemented as keyword overlap between claim and negation patterns.
      2. SUPPORTED: tag match AND candidate evidence value appears (substring)
         in the claim, OR high entailment score from embedding comparison.
      3. PARTIALLY_SUPPORTED: relevant evidence but claim makes stronger
         assertion than evidence text supports.
      4. UNSUPPORTED: no candidates or all candidates have low relevance.

    A proper entailment model (NLI) can replace this logic later; for now
    we use conservative thresholds to avoid false-support errors.
    """

    # Threshold: similarity must exceed this for a candidate to count as relevant
    RELEVANCE_THRESHOLD = 0.30
    # Threshold: evidence value must exceed this substring coverage for SUPPORTED
    ENTAILMENT_THRESHOLD = 0.50
    # Flag SUPPORTED results below this entailment confidence for human review
    FALSE_SUPPORT_FLAG_THRESHOLD = 0.60

    def validate(
        self,
        claim_text: str,
        claim_id: str,
        match: MatchResult,
    ) -> ValidationResult:
        """Classify a claim given its candidate evidence."""
        if not match.candidate_evidence:
            return ValidationResult(
                claim_id=claim_id,
                claim_text=claim_text,
                classification=ValidationClass.UNSUPPORTED,
                matched_evidence=[],
                relevance_score=0.0,
                entailment_score=0.0,
                reasoning="No candidate evidence returned by matcher.",
                is_false_support_candidate=False,
            )

        # --- compute relevance / entailment scores -------------------------
        relevance, entailment, best_row = self._score(claim_text, match)

        # --- contradiction check (highest priority) -----------------------
        if self._check_contradiction(claim_text, match.candidate_evidence):
            return ValidationResult(
                claim_id=claim_id,
                claim_text=claim_text,
                classification=ValidationClass.CONTRADICTED,
                matched_evidence=match.candidate_evidence,
                relevance_score=relevance,
                entailment_score=entailment,
                reasoning="Candidate evidence contradicts the claim.",
                is_false_support_candidate=False,
            )

        # --- entailment decision ------------------------------------------
        if entailment >= self.ENTAILMENT_THRESHOLD and relevance >= self.RELEVANCE_THRESHOLD:
            flag = entailment < self.FALSE_SUPPORT_FLAG_THRESHOLD
            return ValidationResult(
                claim_id=claim_id,
                claim_text=claim_text,
                classification=ValidationClass.SUPPORTED,
                matched_evidence=[best_row] if best_row else match.candidate_evidence[:1],
                relevance_score=relevance,
                entailment_score=entailment,
                reasoning=f"Evidence entails claim (entailment={entailment:.2f}).",
                is_false_support_candidate=flag,
            )

        if relevance >= self.RELEVANCE_THRESHOLD:
            return ValidationResult(
                claim_id=claim_id,
                claim_text=claim_text,
                classification=ValidationClass.PARTIALLY_SUPPORTED,
                matched_evidence=match.candidate_evidence,
                relevance_score=relevance,
                entailment_score=entailment,
                reasoning=(
                    f"Evidence is relevant (relevance={relevance:.2f}) but "
                    f"does not fully entail the claim (entailment={entailment:.2f})."
                ),
                is_false_support_candidate=False,
            )

        return ValidationResult(
            claim_id=claim_id,
            claim_text=claim_text,
            classification=ValidationClass.UNSUPPORTED,
            matched_evidence=[],
            relevance_score=relevance,
            entailment_score=entailment,
            reasoning=f"No relevant candidate evidence (max relevance={relevance:.2f}).",
            is_false_support_candidate=False,
        )

    # ------------------------------------------------------------------ helpers

    def _score(
        self,
        claim_text: str,
        match: MatchResult,
    ) -> tuple[float, float, dict | None]:
        """Return (relevance, entailment, best_evidence_row).

        Relevance: max embedding similarity among candidates (0 if tag-only).
        Entailment: fraction of candidate value tokens present in the claim text.
        """
        claim_lower = claim_text.lower()
        best_relevance = match.max_similarity if not match.tag_match else 0.5
        best_entailment = 0.0
        best_row = None

        for row in match.candidate_evidence:
            value = str(row.get("value", "")).lower()
            if not value:
                continue
            # Entailment proxy: token overlap between evidence value and claim
            val_tokens = set(re.findall(r"\b\w{3,}\b", value))
            claim_tokens = set(re.findall(r"\b\w{3,}\b", claim_lower))
            if val_tokens:
                overlap = len(val_tokens & claim_tokens) / len(val_tokens)
                if overlap > best_entailment:
                    best_entailment = overlap
                    best_row = row

        # Tag match is a strong signal: boost relevance
        if match.tag_match and match.candidate_evidence:
            best_relevance = max(best_relevance, 0.70)

        return best_relevance, best_entailment, best_row

    def _check_contradiction(
        self,
        claim_text: str,
        candidates: list[dict],
    ) -> bool:
        """Detect direct factual/status contradictions between claim and evidence candidates.

        Example:
            Evidence: [whois] status = "expired 2024"
            Claim: "The domain is currently active (WHOIS)" -> CONTRADICTED
        """
        claim_lower = claim_text.lower()
        active_words = {"active", "online", "operational", "running", "valid", "live"}
        inactive_words = {"expired", "inactive", "suspended", "disabled", "closed", "terminated"}

        claim_has_active = any(w in claim_lower for w in active_words)
        claim_has_inactive = any(w in claim_lower for w in inactive_words)

        for row in candidates:
            val_lower = str(row.get("value", "")).lower() + " " + str(row.get("detail", "")).lower()
            val_has_active = any(w in val_lower for w in active_words)
            val_has_inactive = any(w in val_lower for w in inactive_words)

            if claim_has_active and val_has_inactive:
                return True
            if claim_has_inactive and val_has_active:
                return True

        return False
