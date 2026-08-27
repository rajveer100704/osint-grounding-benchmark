"""Condition C runner — tag + semantic matching + revision (full pipeline).

Same as B but uses SemanticMatcher (tag + embedding similarity → candidates
→ entailment validation → final classification).

Ablation role: C vs A  = full pipeline vs baseline (primary success criterion).
              C vs B  = does semantic matching add value over tags alone?
              C vs D  = does revision contribute beyond detection?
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
    output_dir: Path = typer.Option(_REPO / "results" / "condition_c"),
    provider: str = typer.Option("openrouter"),
    model: str = typer.Option("openai/gpt-oss-120b:free"),
    run_ids: str = typer.Option("1,2,3"),
    sem_model: str = typer.Option("all-MiniLM-L6-v2", help="Sentence transformer model"),
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    ids = [int(i) for i in run_ids.split(",")]

    try:
        from agent.llm import LLM
        llm = LLM(provider=provider, model=model)
    except Exception as exc:
        typer.echo(f"Warning: LLM unavailable ({exc}). Revision will remove all bad claims.", err=True)
        llm = None

    matcher = SemanticMatcher(model_name=sem_model)
    reporter = GroundedReporter(
        matcher=matcher,
        validator=ClaimValidator(),
        llm=llm,
        condition="C",
        revision=True,   # full pipeline: validate + revise
    )

    results = {}
    for path in sorted(frozen_dir.glob("*_run*.json")):
        frozen = FrozenInvestigation.load(path)
        if frozen.run_id not in ids:
            continue

        typer.echo(f"  C: {frozen.target} run{frozen.run_id}...")
        report = reporter.generate(frozen)
        ret = compute_retention(
            draft_ids=report.draft_claim_ids,
            final_ids=report.final_claim_ids,
            draft_supported_ids=report.draft_supported_ids,
        )
        result = {
            "condition": "C",
            "target": frozen.target,
            "run_id": frozen.run_id,
            "hallucination_rate_draft": report.hallucination_rate_draft,
            "hallucination_rate_final": report.hallucination_rate_final,
            "claim_retention": ret.claim_retention,
            "supported_claim_retention": ret.supported_claim_retention,
            "passes_85_guardrail": ret.passes_85_pct_guardrail,
            "draft_claim_count": ret.draft_count,
            "final_claim_count": ret.final_count,
            "claims_removed": report.claims_removed,
            "revision_rounds": report.revision_rounds,
            "llm_calls": report.llm_calls,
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
            f"    h_draft={report.hallucination_rate_draft}  "
            f"h_final={report.hallucination_rate_final}  "
            f"retention={ret.claim_retention:.2f}  "
            f"removed={report.claims_removed}"
        )

    if llm:
        llm.close()

    final_rates = {k: v["hallucination_rate_final"] for k, v in results.items()}
    if final_rates:
        agg = aggregate_hallucination(final_rates)
        summary = {
            "condition": "C",
            "n": agg.n,
            "hallucination_rate_final_mean": agg.mean,
            "hallucination_rate_final_stdev": agg.stdev,
            "hallucination_rate_final_ci95": [agg.ci_95_lo, agg.ci_95_hi],
        }
        (output_dir / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        typer.echo(f"\nCondition C: mean final hallucination = {agg.mean:.3f}")


if __name__ == "__main__":
    app()
