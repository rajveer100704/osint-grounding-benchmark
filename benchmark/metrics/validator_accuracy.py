"""Validator Accuracy & Human-Evaluated Grounding Metrics.

Computes:
  1. Claim Detection Metrics: Precision, Recall, F1, Accuracy for CLAIM vs NOT_A_CLAIM
  2. Original Validator Quality: Macro-F1, Per-class P/R/F1 (excluding NOT_A_CLAIM)
  3. Condition B vs Condition C Human Grounding & False-Support Rates:
     - Factual grounding correctness %
     - False-support rate = (Human non-SUPPORTED among predicted/evaluated SUPPORTED) / (Total SUPPORTED)
     - Semantic preservation % (PRESERVED, PARTIALLY_PRESERVED, LOST, INTRODUCED_NEW_INFORMATION)
  4. Inter-annotator agreement: Cohen's kappa for claim_type and grounding (if 2nd annotator file provided)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from sklearn.metrics import classification_report, f1_score, accuracy_score, cohen_kappa_score


def evaluate_human_benchmark(
    master_key_file: Path,
    annotations_file: Path,
    annotator2_file: Path | None = None,
) -> dict:
    master_data = json.loads(master_key_file.read_text(encoding="utf-8"))
    ann_data = json.loads(annotations_file.read_text(encoding="utf-8"))

    master_map = {item["claim_id"]: item for item in master_data}
    ann_map = {item["claim_id"]: item for item in ann_data}

    shared_ids = sorted(set(master_map.keys()) & set(ann_map.keys()))
    if not shared_ids:
        raise ValueError("No matching claim_ids between master key and annotations.")

    # 1. Claim Detection Evaluation (CLAIM vs NOT_A_CLAIM)
    # Heuristic baseline: if claim_text starts with # or -, or ends with ?, classifier considers NOT_A_CLAIM
    y_true_claim_type = []
    y_pred_claim_type = []

    for cid in shared_ids:
        ann = ann_map[cid].get("annotation", {}).get("original", {})
        true_ct = ann.get("claim_type", "").upper()
        if not true_ct:
            continue
        y_true_claim_type.append(true_ct)

        orig_text = master_map[cid]["original_claim_text"].strip()
        # Sentence extractor treats everything as claims; evaluate sentence extractor's claim precision
        pred_ct = "NOT_A_CLAIM" if (orig_text.startswith("#") or orig_text.endswith("?")) else "CLAIM"
        y_pred_claim_type.append(pred_ct)

    claim_det_metrics = {}
    if y_true_claim_type:
        claim_det_metrics = {
            "accuracy": round(accuracy_score(y_true_claim_type, y_pred_claim_type), 4),
            "macro_f1": round(f1_score(y_true_claim_type, y_pred_claim_type, average="macro", zero_division=0), 4),
            "report": classification_report(y_true_claim_type, y_pred_claim_type, zero_division=0, output_dict=True),
        }

    # 2. Original Validator Quality (evaluated ONLY on genuine CLAIM entries)
    y_true_validator = []
    y_pred_validator = []

    for cid in shared_ids:
        ann = ann_map[cid].get("annotation", {}).get("original", {})
        if ann.get("claim_type", "").upper() != "CLAIM":
            continue
        true_g = ann.get("grounding", "").lower()
        pred_g = master_map[cid].get("validator_prediction", "").lower()
        if true_g and pred_g:
            y_true_validator.append(true_g)
            y_pred_validator.append(pred_g)

    validator_metrics = {}
    if y_true_validator:
        labels = ["supported", "partially_supported", "contradicted", "unsupported"]
        validator_metrics = {
            "n_genuine_claims": len(y_true_validator),
            "macro_f1": round(f1_score(y_true_validator, y_pred_validator, labels=labels, average="macro", zero_division=0), 4),
            "accuracy": round(accuracy_score(y_true_validator, y_pred_validator), 4),
            "report": classification_report(y_true_validator, y_pred_validator, labels=labels, zero_division=0, output_dict=True),
        }

    # 3. Condition B vs Condition C Human Grounding & False-Support Evaluation
    cond_metrics = {}
    for cond_key in ["b", "c"]:
        grounding_counts = {"supported": 0, "partially_supported": 0, "contradicted": 0, "unsupported": 0}
        preservation_counts = {"preserved": 0, "partially_preserved": 0, "lost": 0, "introduced_new_information": 0}
        total_eval = 0
        supported_preds = 0
        false_support_cnt = 0

        for cid in shared_ids:
            ann = ann_map[cid].get("annotation", {}).get(cond_key, {})
            c_type = ann.get("claim_type", "").upper()
            if c_type != "CLAIM":
                continue

            g_label = ann.get("grounding", "").lower()
            p_label = ann.get("preservation", "").lower()

            if g_label in grounding_counts:
                grounding_counts[g_label] += 1
                total_eval += 1

            if p_label in preservation_counts:
                preservation_counts[p_label] += 1

            # False support tracking
            rev_type = master_map[cid].get(f"{cond_key}_revision_type", "")
            # If revision maintained or marked as supported/qualified
            if rev_type in ("supported_as_is", "qualified", "narrowed"):
                supported_preds += 1
                if g_label != "supported":
                    false_support_cnt += 1

        human_supported_output_claims_pct = round(grounding_counts["supported"] / total_eval * 100, 1) if total_eval else 0.0
        false_support_rate = round(false_support_cnt / supported_preds, 4) if supported_preds else 0.0

        cond_metrics[cond_key] = {
            "total_claims_evaluated": total_eval,
            "human_supported_output_claims_pct": human_supported_output_claims_pct,
            "correctly_grounded_pct": human_supported_output_claims_pct,
            "false_support_rate": false_support_rate,
            "false_support_count": false_support_cnt,
            "supported_predictions": supported_preds,
            "grounding_distribution": grounding_counts,
            "preservation_distribution": preservation_counts,
        }

    # 4. Inter-annotator agreement (Cohen's Kappa) if 2nd annotator file exists
    inter_annotator_metrics = {}
    if annotator2_file and annotator2_file.exists():
        ann2_data = json.loads(annotator2_file.read_text(encoding="utf-8"))
        ann2_map = {item["claim_id"]: item for item in ann2_data}
        overlap_ids = sorted(set(shared_ids) & set(ann2_map.keys()))

        if overlap_ids:
            # Claim type kappa
            ct1 = [ann_map[cid]["annotation"]["original"].get("claim_type", "").upper() for cid in overlap_ids]
            ct2 = [ann2_map[cid]["annotation"]["original"].get("claim_type", "").upper() for cid in overlap_ids]
            ct_kappa = cohen_kappa_score(ct1, ct2) if set(ct1) | set(ct2) else 0.0

            # Grounding kappa (where both marked CLAIM)
            g1, g2 = [], []
            for cid in overlap_ids:
                if ct1[overlap_ids.index(cid)] == "CLAIM" and ct2[overlap_ids.index(cid)] == "CLAIM":
                    g1.append(ann_map[cid]["annotation"]["original"].get("grounding", "").lower())
                    g2.append(ann2_map[cid]["annotation"]["original"].get("grounding", "").lower())
            g_kappa = cohen_kappa_score(g1, g2) if g1 and g2 else 0.0

            inter_annotator_metrics = {
                "n_overlapping_claims": len(overlap_ids),
                "claim_type_cohens_kappa": round(ct_kappa, 4),
                "grounding_cohens_kappa": round(g_kappa, 4),
            }

    results = {
        "n_shared_claims": len(shared_ids),
        "claim_detection": claim_det_metrics,
        "validator_quality": validator_metrics,
        "human_eval_condition_b": cond_metrics.get("b", {}),
        "human_eval_condition_c": cond_metrics.get("c", {}),
        "inter_annotator_agreement": inter_annotator_metrics,
    }

    out_file = annotations_file.parent / "human_eval_results.json"
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nHuman Evaluation Benchmark Summary saved to {out_file}")
    return results


if __name__ == "__main__":
    _REPO = Path(__file__).resolve().parents[2]
    master_p = _REPO / "benchmark" / "human_eval" / "human_eval_master.json"
    ann_p = _REPO / "benchmark" / "human_eval" / "annotations.json"
    ann2_p = _REPO / "benchmark" / "human_eval" / "annotations_2.json"

    if not ann_p.exists():
        print(f"Annotations file not found at {ann_p}. Perform blind human annotation first.")
        sys.exit(0)

    res = evaluate_human_benchmark(master_p, ann_p, ann2_p if ann2_p.exists() else None)
    print(json.dumps(res, indent=2))
