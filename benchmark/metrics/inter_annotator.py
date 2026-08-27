"""Inter-annotator agreement — Cohen's κ.

Computes Cohen's κ for the two-annotator subset of the human evaluation.
κ separates "validator error" from "genuinely ambiguous task" — if κ is
low, even humans disagree, which contextualises a low validator F1.

Interpretation:
  κ < 0.20:  slight agreement
  0.20–0.40: fair
  0.40–0.60: moderate
  0.60–0.80: substantial
  > 0.80:    almost perfect
"""
from __future__ import annotations

import json
from pathlib import Path

from sklearn.metrics import cohen_kappa_score


def compute_kappa(
    annotations_1: list[dict],
    annotations_2: list[dict],
) -> dict:
    """Compute Cohen's κ for the shared annotation subset.

    Both lists must contain annotations for the same claim_ids in the
    same order, or will be aligned by claim_id.
    """
    # Align by claim_id
    a1 = {a["claim_id"]: a["label"] for a in annotations_1}
    a2 = {a["claim_id"]: a["label"] for a in annotations_2}

    shared_ids = sorted(set(a1.keys()) & set(a2.keys()))
    if not shared_ids:
        raise ValueError("No shared claim_ids between the two annotation files.")

    labels_1 = [a1[cid] for cid in shared_ids]
    labels_2 = [a2[cid] for cid in shared_ids]

    kappa = cohen_kappa_score(labels_1, labels_2)
    agreement_rate = sum(l1 == l2 for l1, l2 in zip(labels_1, labels_2)) / len(shared_ids)

    # Per-class disagreement
    disagreements = [
        {"claim_id": cid, "annotator_1": a1[cid], "annotator_2": a2[cid]}
        for cid in shared_ids if a1[cid] != a2[cid]
    ]

    return {
        "n_shared_claims": len(shared_ids),
        "cohen_kappa": round(kappa, 4),
        "agreement_rate": round(agreement_rate, 4),
        "n_disagreements": len(disagreements),
        "disagreements": disagreements[:20],  # first 20 for inspection
        "interpretation": _interpret(kappa),
    }


def _interpret(kappa: float) -> str:
    if kappa < 0.20:
        return "slight"
    if kappa < 0.40:
        return "fair"
    if kappa < 0.60:
        return "moderate"
    if kappa < 0.80:
        return "substantial"
    return "almost perfect"


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python inter_annotator.py annotations.json annotations_2.json")
        sys.exit(1)
    a1 = json.loads(Path(sys.argv[1]).read_text())
    a2 = json.loads(Path(sys.argv[2]).read_text())
    result = compute_kappa(a1, a2)
    print(json.dumps(result, indent=2))
