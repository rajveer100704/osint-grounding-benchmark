"""Claim retention metrics.

Two distinct metrics required by the experimental design:

1. claim_retention: fraction of all draft claims that survive in the
   final briefing in any form. Guards against trivial improvement
   by deletion.

2. supported_claim_retention: fraction of draft claims that were
   SUPPORTED (by the validator's own assessment) that still appear
   in the final briefing. Guards against the validator over-aggressively
   removing well-evidenced content.

The 85% guardrail on claim_retention is pre-registered. It is an
engineering threshold, not a statistically derived value. Report a
sensitivity analysis at 80/85/90%.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RetentionResult:
    claim_retention: float           # final / draft (all claims)
    supported_claim_retention: float # surviving SUPPORTED claims / all draft SUPPORTED
    draft_count: int
    final_count: int
    draft_supported_count: int
    surviving_supported_count: int
    passes_85_pct_guardrail: bool
    passes_80_pct_guardrail: bool
    passes_90_pct_guardrail: bool


def compute_retention(
    draft_ids: list[str],
    final_ids: list[str],
    draft_supported_ids: list[str],
) -> RetentionResult:
    """
    Args:
        draft_ids: IDs of all claims extracted from the draft briefing.
        final_ids: IDs of claims in the final (post-pipeline) briefing.
        draft_supported_ids: IDs of draft claims classified SUPPORTED by validator.

    Returns a RetentionResult with both retention metrics.
    """
    final_set = set(final_ids)
    total_ret = len(final_ids) / len(draft_ids) if draft_ids else 1.0
    surviving_supported = [i for i in draft_supported_ids if i in final_set]
    sup_ret = (
        len(surviving_supported) / len(draft_supported_ids)
        if draft_supported_ids else 1.0
    )
    return RetentionResult(
        claim_retention=round(total_ret, 4),
        supported_claim_retention=round(sup_ret, 4),
        draft_count=len(draft_ids),
        final_count=len(final_ids),
        draft_supported_count=len(draft_supported_ids),
        surviving_supported_count=len(surviving_supported),
        passes_85_pct_guardrail=total_ret >= 0.85,
        passes_80_pct_guardrail=total_ret >= 0.80,
        passes_90_pct_guardrail=total_ret >= 0.90,
    )
