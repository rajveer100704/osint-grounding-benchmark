"""Condition D runner — tag + semantic matching, detect-only (no revision).

Same matching and validation as Condition C, but the briefing is returned
UNMODIFIED. Labels are assigned but no text is changed.

Ablation role: C vs D isolates whether selective revision, not just detection,
is responsible for improvement. If C hallucination rate > D hallucination rate,
revision is contributing beyond labeling alone.

This is the cleanest ablation in the design: C and D see identical candidates
and validation, differing only in whether the output text is changed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_UPSTREAM = _REPO.parent / "osint-upstream"
sys.path.insert(0, str(_UPSTREAM))
sys.path.insert(0, str(_REPO))

import typer
from adapters.upstream_adapter import FrozenInvestigation
from benchmark.metrics.hallucination import hallucination_rate, aggregate_hallucination
from benchmark.metrics.claim_retention import compute_retention
from reporting.matcher import SemanticMatcher
from reporting.validator import ClaimValidator
from reporting.grounded_reporter import GroundedReporter

app = typer.Typer(add_completion=False)


@app.command()
def run(
    frozen_dir: Path = typer.Option(_REPO / "benchmark" / "frozen"),
    output_dir: Path = typer.Option(_REPO / "results" / "condition_d"),
    run_ids: str = typer.Option("1,2,3"),
    sem_model: str = typer.Option("all-MiniLM-L6-v2"),
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    ids = [int(i) for i in run_ids.split(",")]

    matcher = SemanticMatcher(model_name=sem_model)
    reporter = GroundedReporter(
        matcher=matcher,
        validator=ClaimValidator(),
        llm=None,           # no LLM needed — detect only
        condition="D",
        revision=False,     # KEY: detect-only, no text modification
    )

    results = {}
    for path in sorted(frozen_dir.glob("*_run*.json")):
        frozen = FrozenInvestigation.load(path)
        if frozen.run_id not in ids:
            continue

        typer.echo(f"  D: {frozen.target} run{frozen.run_id}...")
        report = reporter.generate(frozen)

        # D: draft == final (unmodified), so retention = 1.0 always
        # The interesting metrics are the validation labels themselves
        val_counts = {}
        for v in report.validation_results:
            cls = v.classification.value
            val_counts[cls] = val_counts.get(cls, 0) + 1

        result = {
            "condition": "D",
            "target": frozen.target,
            "run_id": frozen.run_id,
            "hallucination_rate_draft": report.hallucination_rate_draft,
            "hallucination_rate_final": report.hallucination_rate_final,  # same as draft
            "claim_count": len(report.draft_claims),
            "validation_counts": val_counts,
            "detection_unsupported_rate": (
                val_counts.get("unsupported", 0) / len(report.draft_claims)
                if report.draft_claims else 0.0
            ),
            "detection_contradicted_rate": (
                val_counts.get("contradicted", 0) / len(report.draft_claims)
                if report.draft_claims else 0.0
            ),
            "elapsed_s": report.elapsed_s,
            "evidence_count": len(frozen.evidence_pool),
            "tools_called": frozen.tools_called,
            "run_metadata": frozen.run_metadata.to_dict(),
        }
        key = f"{frozen.target}_run{frozen.run_id}"
        results[key] = result
        (output_dir / f"{path.stem}.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        typer.echo(
            f"    h={report.hallucination_rate_draft}  "
            f"unsupported_detected={val_counts.get('unsupported', 0)}  "
            f"supported={val_counts.get('supported', 0)}"
        )

    # Aggregate detection rates
    if results:
        det_rates = {k: v["detection_unsupported_rate"] for k, v in results.items()}
        agg = aggregate_hallucination(det_rates)  # reuse same aggregation
        summary = {
            "condition": "D",
            "n": agg.n,
            "detection_unsupported_rate_mean": agg.mean,
            "detection_unsupported_rate_stdev": agg.stdev,
            "note": (
                "D is detect-only. hallucination_rate_final == hallucination_rate_draft. "
                "Compare C vs D to isolate the contribution of revision."
            ),
        }
        (output_dir / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        typer.echo(f"\nCondition D: mean detection unsupported = {agg.mean:.3f}")


if __name__ == "__main__":
    app()
