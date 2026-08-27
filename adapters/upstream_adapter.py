"""Frozen upstream investigation artifact.

Wraps a single upstream agent run. B, C, D conditions all load from
the same saved FrozenInvestigation — never re-run the upstream agent.
This is the core experimental control: any difference between conditions
comes from the reporting pipeline, not from agent stochasticity.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

# Make upstream importable without installing it
_UPSTREAM = Path(__file__).resolve().parents[1].parent / "osint-upstream"
if str(_UPSTREAM) not in sys.path:
    sys.path.insert(0, str(_UPSTREAM))

from memory.evidence import Evidence  # noqa: E402 — upstream import


@dataclass
class RunMetadata:
    """Provenance record for one upstream run.

    Every field is required. ``fallback_occurred`` captures whether
    OpenRouter silently routed to a different provider than requested —
    a documented confound in the experiment.
    """
    model: str                       # "openai/gpt-oss-120b:free"
    provider: str                    # "openrouter"
    actual_upstream_provider: str    # from response headers / LLM client
    routing_mode: str                # "fixed" | "auto"
    fallback_occurred: bool          # True if provider differed from requested
    temperature: float
    reasoning_effort: str            # e.g. "default" — record whatever is set
    max_tokens: int
    timestamp: str                   # ISO-8601 UTC
    run_id: int                      # 1, 2, or 3

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RunMetadata":
        return cls(**d)


@dataclass
class FrozenInvestigation:
    """The immutable result of one upstream agent run.

    ``draft_briefing`` is the raw LLM output from node_done / REPORTER.
    It is never modified. Conditions A/B/C/D all receive this identical
    text as their starting point.

    ``evidence_pool`` is the list of Evidence rows accumulated during
    the upstream investigation. Serialised as dicts for JSON portability.
    """
    target: str
    run_id: int
    evidence_pool: list[dict[str, Any]]   # Evidence.to_dict() rows
    draft_briefing: str                   # raw REPORTER output, never modified
    trace: list[str]                      # chronological thought-action log
    run_metadata: RunMetadata
    finish_reason: str = ""               # "covered_all_tools" | "budget_exhausted" | "agent_stopped"
    tools_called: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------ I/O
    def save(self, directory: Path) -> Path:
        """Save to <directory>/<target>_run<run_id>.json."""
        directory.mkdir(parents=True, exist_ok=True)
        safe = self.target.replace("/", "_").replace(".", "_")
        path = directory / f"{safe}_run{self.run_id}.json"
        payload = {
            "target": self.target,
            "run_id": self.run_id,
            "evidence_pool": self.evidence_pool,
            "draft_briefing": self.draft_briefing,
            "trace": self.trace,
            "run_metadata": self.run_metadata.to_dict(),
            "finish_reason": self.finish_reason,
            "tools_called": self.tools_called,
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "FrozenInvestigation":
        d = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            target=d["target"],
            run_id=d["run_id"],
            evidence_pool=d["evidence_pool"],
            draft_briefing=d["draft_briefing"],
            trace=d["trace"],
            run_metadata=RunMetadata.from_dict(d["run_metadata"]),
            finish_reason=d.get("finish_reason", ""),
            tools_called=d.get("tools_called", []),
        )

    def evidence_objects(self) -> list[Evidence]:
        """Re-hydrate evidence dicts into upstream Evidence dataclasses."""
        return [
            Evidence(
                tool=r["tool"], target=r["target"], kind=r["kind"],
                value=r["value"], source=r["source"],
                detail=r.get("detail", ""),
                confidence=r.get("confidence", 0.95),
            )
            for r in self.evidence_pool
        ]
