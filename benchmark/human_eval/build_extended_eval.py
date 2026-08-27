"""Extended Human Evaluation Dataset Builder (Blind Presentation Layer).

Builds:
  1. `benchmark/human_eval/annotation_input.json` — Blind input for human annotators
     - Contains FULL evidence pool for target/run
     - Stripped of model predictions, strata, revision-types, and condition names
     - Structured 2-level annotation schema (claim_type + grounding + preservation)
  2. `benchmark/human_eval/human_eval_master.json` — Master key with full metadata
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

from adapters.upstream_adapter import FrozenInvestigation
from reporting.extractor import SentenceExtractor
from reporting.grounded_reporter import GroundedReporter
from reporting.matcher import TagMatcher, SemanticMatcher
from reporting.validator import ClaimValidator


def _load_api_key() -> str | None:
    return os.environ.get("OPENROUTER_API_KEY") or None


def build_extended_eval(
    sample_file: Path,
    frozen_dir: Path,
    out_dir: Path,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    blind_sample = json.loads(sample_file.read_text(encoding="utf-8"))
    sample_by_key: dict[tuple[str, int], list[dict]] = {}
    for item in blind_sample:
        key = (item["target"], item["run_id"])
        sample_by_key.setdefault(key, []).append(item)

    b_reporter = GroundedReporter(
        matcher=TagMatcher(),
        validator=ClaimValidator(),
        llm=None,
        condition="B",
        revision=True,
    )

    api_key = _load_api_key()
    if api_key:
        from agent.llm import LLM
        llm_c = LLM(provider="openrouter", model="openai/gpt-oss-120b")
    else:
        llm_c = None

    c_reporter = GroundedReporter(
        matcher=SemanticMatcher(),
        validator=ClaimValidator(),
        llm=llm_c,
        condition="C",
        revision=True,
    )

    master_records: list[dict] = []
    annotation_input_records: list[dict] = []

    print(f"Building evaluation dataset for {len(set(sample_by_key.keys()))} unique (target, run) pairs...")

    for path in sorted(frozen_dir.glob("*.json")):
        frozen = FrozenInvestigation.load(path)
        key = (frozen.target, frozen.run_id)
        if key not in sample_by_key:
            continue

        b_report = b_reporter.generate(frozen)
        c_report = c_reporter.generate(frozen)

        b_rev_map = {rev.original_text: rev for rev in b_report.revisions}
        c_rev_map = {rev.original_text: rev for rev in c_report.revisions}

        # Full evidence pool formatted cleanly for annotators
        full_evidence = [
            {"tool": e.get("tool"), "kind": e.get("kind"), "value": e.get("value"), "detail": e.get("detail", "")}
            for e in frozen.evidence_pool
        ]
        excerpt_evidence = full_evidence[:5]

        for item in sample_by_key[key]:
            original_text = item["claim_text"]
            b_rev = b_rev_map.get(original_text)
            c_rev = c_rev_map.get(original_text)

            b_out_text = b_rev.revised_text if b_rev else original_text
            c_out_text = c_rev.revised_text if c_rev else original_text

            # Master record (contains full analytical metadata)
            master_records.append({
                "claim_id": item["claim_id"],
                "target": item["target"],
                "run_id": item["run_id"],
                "original_claim_text": original_text,
                "b_output": b_out_text,
                "c_output": c_out_text,
                "b_revision_type": b_rev.revision_type if b_rev else "not_processed",
                "c_revision_type": c_rev.revision_type if c_rev else "not_processed",
                "validator_prediction": item.get("strata", {}).get("validator_predicted_class", ""),
                "full_evidence_pool": full_evidence,
                "evidence_pool_excerpt": excerpt_evidence,
            })

            # Blind annotation input record (strictly no predictions or revision types)
            annotation_input_records.append({
                "claim_id": item["claim_id"],
                "target": item["target"],
                "run_id": item["run_id"],
                "original_claim_text": original_text,
                "b_output": b_out_text,
                "c_output": c_out_text,
                "full_evidence_pool": full_evidence,
                "evidence_pool_excerpt": excerpt_evidence,
                "annotation": {
                    "original": {
                        "claim_type": "",      # "CLAIM" | "NOT_A_CLAIM"
                        "grounding": "",       # "SUPPORTED" | "PARTIALLY_SUPPORTED" | "CONTRADICTED" | "UNSUPPORTED" (if CLAIM)
                        "notes": "",
                    },
                    "b": {
                        "claim_type": "",      # "CLAIM" | "NOT_A_CLAIM"
                        "grounding": "",       # "SUPPORTED" | "PARTIALLY_SUPPORTED" | "CONTRADICTED" | "UNSUPPORTED" (if CLAIM)
                        "preservation": "",   # "PRESERVED" | "PARTIALLY_PRESERVED" | "LOST" | "INTRODUCED_NEW_INFORMATION"
                        "notes": "",
                    },
                    "c": {
                        "claim_type": "",      # "CLAIM" | "NOT_A_CLAIM"
                        "grounding": "",       # "SUPPORTED" | "PARTIALLY_SUPPORTED" | "CONTRADICTED" | "UNSUPPORTED" (if CLAIM)
                        "preservation": "",   # "PRESERVED" | "PARTIALLY_PRESERVED" | "LOST" | "INTRODUCED_NEW_INFORMATION"
                        "notes": "",
                    },
                    "annotator_id": "",
                },
            })

    master_out = out_dir / "human_eval_master.json"
    master_out.write_text(json.dumps(master_records, indent=2), encoding="utf-8")

    input_out = out_dir / "annotation_input.json"
    input_out.write_text(json.dumps(annotation_input_records, indent=2), encoding="utf-8")

    # Also save template for second annotator (inter-annotator agreement subset)
    subset_out = out_dir / "annotation_input_subset.json"
    subset_out.write_text(json.dumps(annotation_input_records[:50], indent=2), encoding="utf-8")

    print(f"\nEvaluation dataset build complete:")
    print(f"  Total records: {len(annotation_input_records)}")
    print(f"  Master key:           {master_out}")
    print(f"  Blind annotator file: {input_out}")
    print(f"  Annotator 2 subset:   {subset_out}")


if __name__ == "__main__":
    sample_file = _REPO / "benchmark" / "human_eval" / "sample_claims.json"
    frozen_dir = _REPO / "benchmark" / "frozen"
    out_dir = _REPO / "benchmark" / "human_eval"
    build_extended_eval(sample_file, frozen_dir, out_dir)
