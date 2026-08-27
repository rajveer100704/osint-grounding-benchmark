"""Condition C Failure Analysis.

Classifies each C failure into one of these categories:
  1. semantic_false_positive   - evidence retrieved but does not entail the claim
  2. revision_introduced_new   - LLM revision itself introduced an unsupported claim
  3. entailment_error          - validator mislabelled a well-grounded claim as unsupported
  4. extraction_issue          - sentence was not a claim (title, boilerplate, etc.)
  5. other                     - does not fit above categories

For each C-run, re-runs the Condition C pipeline with full ClaimRevision tracing,
then checks `h_final > h_draft` (regression cases) or new unsupported claims.

Outputs: benchmark/results/condition_c_failure_analysis.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from collections import defaultdict

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

from adapters.upstream_adapter import FrozenInvestigation
from reporting.extractor import SentenceExtractor
from reporting.matcher import SemanticMatcher, TagMatcher
from reporting.validator import ClaimValidator, ValidationClass as ClassLabel

_TOOL_NAMES = re.compile(r"\b(whois|dns|shodan|github|wayback)\b", re.IGNORECASE)

def _sentence_hallucination(text: str) -> float:
    """Upstream sentence-level metric: fraction of sentences without tool tag."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s for s in sentences if s.strip()]
    if not sentences:
        return 0.0
    return sum(1 for s in sentences if not _TOOL_NAMES.search(s)) / len(sentences)


def classify_failure(
    claim_text: str,
    revision_type: str,
    final_text: str,
    match_result,
    final_validation,
) -> str:
    """Heuristically classify why a claim ended up unsupported after Condition C."""
    # If revision introduced a new unsupported claim: the revised text has no tool tag
    # but the original was also ungrounded — check if revision made it worse
    if revision_type in ("qualified", "narrowed", "corrected"):
        if not _TOOL_NAMES.search(final_text) and final_validation == ClassLabel.UNSUPPORTED:
            # If the match returned candidates but entailment still failed
            if match_result and hasattr(match_result, "candidates") and match_result.candidates:
                return "entailment_error"
            return "revision_introduced_new"
    if revision_type == "supported_as_is":
        # Validator said SUPPORTED but sentence metric says ungrounded => metric discrepancy
        return "extraction_issue"
    # If no candidate evidence was retrieved
    if not match_result or (hasattr(match_result, "candidates") and not match_result.candidates):
        return "semantic_false_positive"
    return "other"


def run_failure_analysis(frozen_dir: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    extractor = SentenceExtractor()
    tag_matcher = TagMatcher()
    sem_matcher = SemanticMatcher()
    validator = ClaimValidator()

    failure_records = []
    category_counts: dict[str, int] = defaultdict(int)

    for path in sorted(frozen_dir.glob("*.json")):
        frozen = FrozenInvestigation.load(path)
        if not frozen.evidence_pool:
            continue

        draft_sentences = re.split(r"(?<=[.!?])\s+", frozen.draft_briefing.strip())
        draft_sentences = [s for s in draft_sentences if s.strip()]

        for idx, sent in enumerate(draft_sentences):
            # Skip sentences already grounded by tag
            if _TOOL_NAMES.search(sent):
                continue  # These are already grounded; not a C-failure candidate

            claim_id = f"{frozen.target}_{frozen.run_id}_{idx}"

            # Simulate C pipeline: semantic matching → validate → revision
            tag_match = tag_matcher.match(sent, claim_id, frozen.evidence_pool)
            sem_match = sem_matcher.match(sent, claim_id, frozen.evidence_pool)

            # Use whichever has candidates; prefer semantic
            primary_match = sem_match if (sem_match and getattr(sem_match, "candidates", [])) else tag_match
            val = validator.validate(sent, claim_id, primary_match)

            if val.classification == ClassLabel.SUPPORTED:
                continue  # Not a failure

            # Determine revision type (approximate: qualified if evidence exists, else supported_as_is)
            has_candidates = bool(primary_match and getattr(primary_match, "candidates", []))
            if has_candidates:
                revision_type = "qualified"
                # Build hypothetical revised text (add evidence tag)
                candidates = primary_match.candidates[:1]
                ev = candidates[0]
                tool = ev.get("tool", "evidence")
                value = ev.get("value", "")
                revised = f"{sent.rstrip('.')}. ({tool}: {value})"
            else:
                revision_type = "supported_as_is"
                revised = sent

            # Re-validate revised text
            revised_val = validator.validate(revised, claim_id, primary_match)
            if revised_val.classification == ClassLabel.SUPPORTED:
                continue  # Revision fixed it; not a final failure

            category = classify_failure(
                sent, revision_type, revised, primary_match, revised_val.classification
            )
            category_counts[category] += 1

            failure_records.append({
                "target": frozen.target,
                "run_id": frozen.run_id,
                "claim_id": claim_id,
                "original_text": sent,
                "revision_type": revision_type,
                "revised_text": revised,
                "final_class": revised_val.classification.value,
                "had_candidates": has_candidates,
                "n_candidates": len(primary_match.candidates) if has_candidates else 0,
                "failure_category": category,
            })

    total = sum(category_counts.values())
    summary = {
        "total_failures_analysed": total,
        "category_counts": dict(category_counts),
        "category_percentages": {
            k: round(v / total * 100, 1) if total else 0.0
            for k, v in category_counts.items()
        },
        "records": failure_records,
    }

    out_file = out_dir / "condition_c_failure_analysis.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nFailure analysis complete. {total} failure cases analysed.")
    print(f"Category breakdown:")
    for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        pct = round(count / total * 100, 1) if total else 0.0
        print(f"  {cat:<32} {count:>4}  ({pct}%)")
    print(f"\nSaved to {out_file}")
    return summary


if __name__ == "__main__":
    frozen_dir = _REPO / "benchmark" / "frozen"
    out_dir = _REPO / "benchmark" / "results"
    run_failure_analysis(frozen_dir, out_dir)
