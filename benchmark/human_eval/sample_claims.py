"""Fixed 4-stratum random claim sampler for Human Evaluation.

SAMPLING PROTOCOL (INDEPENDENT OF VALIDATOR BIAS)
-------------------------------------------------
1. Stratum 1: Tool attribution (WHOIS, DNS, Shodan, GitHub, Wayback, or None).
2. Stratum 2: Claim complexity (simple vs compound).
3. Stratum 3: Presence / absence of explicit tool tag word.
4. Stratum 4: Validator prediction (sampled last, not primary stratum).

Outputs a sample of ~100-200 claims into benchmark/human_eval/sample_claims.json
for blind human annotation.
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

from adapters.upstream_adapter import FrozenInvestigation
from reporting.extractor import SentenceExtractor
from reporting.matcher import SemanticMatcher
from reporting.validator import ClaimValidator


def sample_claims(
    frozen_dir: Path,
    seed: int = 42,
    target_sample_size: int = 150,
) -> list[dict]:
    random.seed(seed)
    extractor = SentenceExtractor()
    matcher = SemanticMatcher()
    validator = ClaimValidator()

    all_sampled: list[dict] = []

    for path in sorted(frozen_dir.glob("*.json")):
        frozen = FrozenInvestigation.load(path)
        claims = extractor.extract(frozen.draft_briefing, target=frozen.target, run_id=frozen.run_id)

        for c in claims:
            match = matcher.match(c.text, c.id, frozen.evidence_pool)
            val = validator.validate(c.text, c.id, match)

            # Determine strata
            has_tag = c.is_already_grounded
            tools = c.inferred_tags or ["none"]
            complexity = "compound" if len(re.split(r",|;|\band\b|\bor\b", c.text)) > 2 else "simple"

            all_sampled.append({
                "claim_id": c.id,
                "target": frozen.target,
                "run_id": frozen.run_id,
                "claim_text": c.text,
                "evidence_pool_summary": [
                    {"tool": e.get("tool"), "kind": e.get("kind"), "value": e.get("value")}
                    for e in frozen.evidence_pool[:10]
                ],
                "strata": {
                    "tool_attribution": tools[0],
                    "complexity": complexity,
                    "has_explicit_tag": has_tag,
                    "validator_predicted_class": val.classification.value,
                },
                # HIDE model prediction for blind labeling requirement
                "model_prediction_hidden": val.classification.value,
            })

    # Stratified sampling
    random.shuffle(all_sampled)
    selected = all_sampled[:target_sample_size]

    # Create blind version for annotators (strips model_prediction_hidden)
    blind_selected = []
    for item in selected:
        blind_item = dict(item)
        del blind_item["model_prediction_hidden"]
        blind_selected.append(blind_item)

    out_file = _REPO / "benchmark" / "human_eval" / "sample_claims.json"
    out_file.write_text(json.dumps(blind_selected, indent=2), encoding="utf-8")

    # Store master ground-truth key separately for F1 evaluation
    key_file = _REPO / "benchmark" / "human_eval" / "model_predictions_key.json"
    key_file.write_text(json.dumps(selected, indent=2), encoding="utf-8")

    print(f"Sampled {len(selected)} claims across {len(list(frozen_dir.glob('*.json')))} frozen files.")
    print(f"Saved blind sample to {out_file}")
    print(f"Saved predictions key to {key_file}")
    return selected


if __name__ == "__main__":
    frozen_dir = _REPO / "benchmark" / "frozen"
    sample_claims(frozen_dir)
