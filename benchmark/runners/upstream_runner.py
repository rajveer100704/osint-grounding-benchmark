"""Upstream investigation runner — Phase 4.

Runs the upstream agent on each target and saves a FrozenInvestigation
to disk. Conditions A/B/C/D all load from these frozen artifacts.
Never applies any reporting pipeline here.

Usage:
    python -m benchmark.runners.upstream_runner \
        --targets benchmark/datasets/targets_20.json \
        --frozen-dir benchmark/frozen \
        --run-id 1 \
        --provider openrouter \
        --model openai/gpt-oss-120b:free
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_UPSTREAM = _REPO.parent / "osint-upstream"
sys.path.insert(0, str(_UPSTREAM))
sys.path.insert(0, str(_REPO))

import typer
from adapters.upstream_adapter import FrozenInvestigation, RunMetadata

app = typer.Typer(add_completion=False)


@app.command()
def run(
    targets: Path = typer.Option(_REPO / "benchmark" / "datasets" / "targets_20.json"),
    frozen_dir: Path = typer.Option(_REPO / "benchmark" / "frozen"),
    run_id: int = typer.Option(1, help="Run index (1, 2, or 3)"),
    provider: str = typer.Option("openrouter"),
    model: str = typer.Option("openai/gpt-oss-120b:free"),
    budget: int = typer.Option(10),
    skip_existing: bool = typer.Option(True),
    overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite existing frozen artifacts"),
    authority: str = typer.Option(
        "Academic research; targets are .gov, .edu, large NGOs, "
        "or RFC-reserved domains; passive sources only."
    ),
) -> None:
    from agent.graph import build_graph
    from agent.llm import LLM, LLMError

    target_list = json.loads(targets.read_text())["targets"]

    try:
        llm = LLM(provider=provider, model=model)
    except LLMError as exc:
        typer.echo(f"LLM error: {exc}", err=True)
        raise typer.Exit(2)

    graph = build_graph(llm=llm)

    for entry in target_list:
        target = entry["target"]
        safe = target.replace("/", "_").replace(".", "_")
        out_path = frozen_dir / f"{safe}_run{run_id}.json"

        if skip_existing and not overwrite and out_path.exists():
            typer.echo(f"  skip {target} (run {run_id} already frozen)")
            continue

        typer.echo(f"  running {target} (run {run_id})...")
        t0 = time.monotonic()

        final = None
        for attempt in range(1, 4):
            try:
                final = graph.invoke(
                    {
                        "target": target, "budget": budget,
                        "iteration": 0, "tools_called": [], "evidence": [],
                        "trace": [], "elapsed_ms_per_tool": {},
                    },
                    {"recursion_limit": budget * 4 + 8},
                )
                break
            except Exception as exc:
                if "429" in str(exc) and attempt < 3:
                    wait_s = 15 * attempt
                    typer.echo(f"  HTTP 429 rate limit on {target}, waiting {wait_s}s (attempt {attempt}/3)...", err=True)
                    time.sleep(wait_s)
                else:
                    typer.echo(f"  agent error on {target}: {exc}", err=True)
                    break

        if not final:
            continue

        elapsed = time.monotonic() - t0
        time.sleep(3)  # inter-target pacing delay

        # Capture provider routing metadata
        # OpenRouter returns provider info in response; LLM client may expose it
        actual_provider = getattr(llm, "_last_provider", model)

        metadata = RunMetadata(
            model=llm.model,
            provider=provider,
            actual_upstream_provider=actual_provider,
            routing_mode="auto",          # update if pinning is configured
            fallback_occurred=False,      # update from response headers if available
            temperature=0.0,              # record from LLM config
            reasoning_effort="default",
            max_tokens=600,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            run_id=run_id,
        )

        frozen = FrozenInvestigation(
            target=target,
            run_id=run_id,
            evidence_pool=final.get("evidence", []),
            draft_briefing=final.get("final_report", ""),
            trace=final.get("trace", []),
            run_metadata=metadata,
            finish_reason=final.get("finish_reason", "agent_stopped"),
            tools_called=final.get("tools_called", []),
        )

        saved = frozen.save(frozen_dir)
        typer.echo(f"    saved -> {saved.name}  ({elapsed:.1f}s)")

    llm.close()
    typer.echo("Done.")


if __name__ == "__main__":
    app()
