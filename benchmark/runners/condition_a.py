"""Condition A runner — upstream reporter applied to frozen artifact.

Condition A is the reference baseline: take the frozen upstream report
(draft_briefing from node_done) and measure it with the common evaluator.
No modifications are made to the briefing. This gives us the controlled
baseline against which B/C/D are compared.

The hallucination_rate computed here should match the upstream published
result (30.5% mean) when run on the same model/config — differences
are documented confounds.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

import typer
from adapters.upstream_adapter import FrozenInvestigation
from benchmark.metrics.hallucination import hallucination_rate, aggregate_hallucination
from benchmark.metrics.claim_retention import compute_retention
from reporting.extractor import SentenceExtractor

app = typer.Typer(add_completion=False)


@app.command()
def run(
    frozen_dir: Path = typer.Option(_REPO / "benchmark" / "frozen"),
    output_dir: Path = typer.Option(_REPO / "results" / "condition_a"),
    run_ids: str = typer.Option("1,2,3", help="Comma-separated run IDs to process"),
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    extractor = SentenceExtractor()
    ids = [int(i) for i in run_ids.split(",")]

    results = {}
    for path in sorted(frozen_dir.glob("*_run*.json")):
        frozen = FrozenInvestigation.load(path)
        if frozen.run_id not in ids:
            continue

        t0 = time.monotonic()

        # Condition A: measure the draft briefing, no modification
        draft = frozen.draft_briefing
        claims = extractor.extract(draft, target=frozen.target, run_id=frozen.run_id)
        h_rate = hallucination_rate(draft)

        # For retention: A has no revision, so draft = final
        ret = compute_retention(
            draft_ids=[c.id for c in claims],
            final_ids=[c.id for c in claims],
            draft_supported_ids=[],  # no validation in condition A
        )

        elapsed = time.monotonic() - t0
        result = {
            "condition": "A",
            "target": frozen.target,
            "run_id": frozen.run_id,
            "hallucination_rate": h_rate,
            "sentence_count": len(claims),
            "grounded_count": sum(1 for c in claims if c.is_already_grounded),
            "finish_reason": frozen.finish_reason,
            "tools_called": frozen.tools_called,
            "evidence_count": len(frozen.evidence_pool),
            "elapsed_s": round(elapsed, 3),
            "run_metadata": frozen.run_metadata.to_dict(),
        }
        key = f"{frozen.target}_run{frozen.run_id}"
        results[key] = result

        out_path = output_dir / f"{path.stem}.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        typer.echo(f"  {frozen.target} run{frozen.run_id}: h={h_rate}  sentences={len(claims)}")

    # Aggregate
    per_target = {k: v["hallucination_rate"] for k, v in results.items()}
    if per_target:
        agg = aggregate_hallucination(per_target)
        summary = {
            "condition": "A",
            "n": agg.n,
            "hallucination_rate_mean": agg.mean,
            "hallucination_rate_median": agg.median,
            "hallucination_rate_stdev": agg.stdev,
            "hallucination_rate_ci95_lo": agg.ci_95_lo,
            "hallucination_rate_ci95_hi": agg.ci_95_hi,
        }
        (output_dir / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        typer.echo(
            f"\nCondition A: mean hallucination = {agg.mean:.3f} +/- {agg.stdev:.3f} "
            f"[{agg.ci_95_lo:.3f}, {agg.ci_95_hi:.3f}]"
        )


if __name__ == "__main__":
    app()
