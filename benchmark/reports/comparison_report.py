"""Comparison and ablation report generator across Conditions A, B, C, D."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]


def main():
    res_a = _load_results(_REPO / "results" / "condition_a")
    res_b = _load_results(_REPO / "results" / "condition_b")
    res_c = _load_results(_REPO / "results" / "condition_c")
    res_d = _load_results(_REPO / "results" / "condition_d")

    report = {
        "condition_a": _summarize(res_a, "hallucination_rate"),
        "condition_b": _summarize(res_b, "hallucination_rate_final", "claim_retention"),
        "condition_c": _summarize(res_c, "hallucination_rate_final", "claim_retention"),
        "condition_d": _summarize(res_d, "hallucination_rate_draft", "detection_unsupported_rate"),
    }

    out_path = _REPO / "results" / "comparison_summary.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Comparison report written to {out_path}")
    print(json.dumps(report, indent=2))


def _load_results(directory: Path) -> list[dict]:
    if not directory.exists():
        return []
    results = []
    for p in directory.glob("*.json"):
        if p.name == "summary.json":
            continue
        results.append(json.loads(p.read_text(encoding="utf-8")))
    return results


def _summarize(items: list[dict], metric1: str, metric2: str | None = None) -> dict:
    if not items:
        return {"n": 0}
    vals1 = [i[metric1] for i in items if metric1 in i]
    summary = {
        "n": len(items),
        f"{metric1}_mean": round(statistics.mean(vals1), 3) if vals1 else None,
        f"{metric1}_stdev": round(statistics.stdev(vals1), 3) if len(vals1) > 1 else 0.0,
    }
    if metric2:
        vals2 = [i[metric2] for i in items if metric2 in i]
        summary[f"{metric2}_mean"] = round(statistics.mean(vals2), 3) if vals2 else None
    return summary


if __name__ == "__main__":
    main()
