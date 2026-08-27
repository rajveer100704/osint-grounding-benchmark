"""Condition B revision-type breakdown analysis.

Runs the Condition B pipeline (tag-only matching, deterministic repair-first)
over all 60 frozen artifacts and counts revision types:
  supported_as_is | narrowed | qualified | corrected | deleted

This answers the question: how did B achieve 0% — by genuine repair or by
superficial tag attachment?

Also samples 10 revisions for qualitative inspection.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

from adapters.upstream_adapter import FrozenInvestigation
from reporting.grounded_reporter import GroundedReporter
from reporting.matcher import TagMatcher
from reporting.validator import ClaimValidator

def run_b_revision_breakdown(frozen_dir: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    matcher = TagMatcher()
    validator = ClaimValidator()
    # Condition B: no LLM, deterministic tag-only repair
    reporter = GroundedReporter(
        matcher=matcher,
        validator=validator,
        llm=None,
        condition="B",
        revision=True,
    )

    type_counts: dict[str, int] = defaultdict(int)
    examples: list[dict] = []
    total_claims = 0

    for path in sorted(frozen_dir.glob("*.json")):
        frozen = FrozenInvestigation.load(path)
        if not frozen.evidence_pool:
            continue
        report = reporter.generate(frozen)
        for rev in report.revisions:
            type_counts[rev.revision_type] += 1
            total_claims += 1
            if len(examples) < 5 and rev.revision_type != "supported_as_is":
                examples.append({
                    "target": frozen.target,
                    "run_id": frozen.run_id,
                    "revision_type": rev.revision_type,
                    "original": rev.original_text,
                    "revised": rev.revised_text,
                    "evidence_used": rev.evidence_used[:3],
                })

    result = {
        "total_claims_processed": total_claims,
        "revision_type_counts": dict(type_counts),
        "revision_type_percentages": {
            k: round(v / total_claims * 100, 1) if total_claims else 0.0
            for k, v in type_counts.items()
        },
        "sample_non_trivial_revisions": examples,
    }

    out_file = out_dir / "condition_b_revision_breakdown.json"
    out_file.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"\nCondition B revision breakdown ({total_claims} total claim revisions across 60 runs):")
    for rt, cnt in sorted(type_counts.items(), key=lambda x: -x[1]):
        pct = round(cnt / total_claims * 100, 1)
        print(f"  {rt:<20} {cnt:>5}  ({pct}%)")

    print(f"\nSample non-trivial revisions:")
    for ex in examples:
        print(f"  [{ex['revision_type']}] {ex['target']} run{ex['run_id']}")
        print(f"    original: {ex['original'][:120]}")
        print(f"    revised:  {ex['revised'][:120]}")
        print(f"    evidence: {ex['evidence_used']}")
        print()

    print(f"Saved to {out_file}")
    return result


if __name__ == "__main__":
    frozen_dir = _REPO / "benchmark" / "frozen"
    out_dir = _REPO / "benchmark" / "results"
    run_b_revision_breakdown(frozen_dir, out_dir)
