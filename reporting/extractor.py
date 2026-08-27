r"""Claim extractor — deterministic sentence segmentation.

PRIMARY STRATEGY: SentenceExtractor
------------------------------------
Uses the identical regex as the upstream hallucination metric:
    re.split(r"(?<=[.!?])\s+", text)

One Claim per sentence. No LLM involved. This preserves the upstream
metric's unit of measurement, making results directly comparable to
the published 30.5% reference and easy to defend:

    "We retained the upstream sentence-level unit. We did not use
    another model to decide what counts as a claim."

SECONDARY STRATEGY: SubclaimExtractor
---------------------------------------
LLM-based subclaim decomposition (Condition E only). Never used in
the primary A/B/C/D evaluation. Kept here for optional extension.

Claim IDs are stable: "{target}_{run_id}_{sentence_idx:03d}".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from benchmark.metrics.hallucination import split_sentences, is_grounded

_TOOL_TAGS = ("whois", "dns", "shodan", "github", "wayback")


@dataclass
class Claim:
    """A single sentence from the briefing, treated as one verifiable unit."""
    id: str                       # "{target}_{run_id}_{idx:03d}"
    text: str                     # raw sentence text
    sentence_idx: int             # 0-indexed position in briefing
    inferred_tags: list[str]      # tool names found in the sentence text
    is_already_grounded: bool     # True if sentence already contains a tool tag
    extraction_method: str        # "sentence" | "subclaim"


class SentenceExtractor:
    """Deterministic sentence-level claim extraction.

    Uses the same regex as the upstream hallucination metric so that
    every sentence the metric evaluates is also a Claim we validate.
    """

    def extract(self, briefing: str, *, target: str, run_id: int) -> list[Claim]:
        """Return one Claim per non-empty sentence."""
        sentences = split_sentences(briefing)
        claims = []
        for idx, text in enumerate(sentences):
            tags = [t for t in _TOOL_TAGS if re.search(rf"\b{t}\b", text, re.I)]
            claims.append(Claim(
                id=f"{target}_{run_id}_{idx:03d}",
                text=text,
                sentence_idx=idx,
                inferred_tags=tags,
                is_already_grounded=is_grounded(text),
                extraction_method="sentence",
            ))
        return claims
