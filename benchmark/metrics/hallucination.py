"""Hallucination rate metric.

Ported verbatim from the upstream eval/run_eval.py and eval/consolidate.py.
Both upstream scripts use the identical regex — we preserve that exactly
so our condition-A results are directly comparable to the published 30.5%.

Unit: sentence (split on sentence-ending punctuation + whitespace).
A sentence is "grounded" if it contains at least one tool name (case-insensitive).
Hallucination rate = fraction of sentences with NO tool name.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

_TOOL_TAGS = ("whois", "dns", "shodan", "github", "wayback")
_TAG_REGEXES = [re.compile(rf"\b{t}\b", re.I) for t in _TOOL_TAGS]


def split_sentences(text: str) -> list[str]:
    r"""Split on sentence-ending punctuation + whitespace.

    Identical to upstream's re.split(r"(?<=[.!?])\s+", text).
    Exposed separately so SentenceExtractor can reuse it.
    """
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def is_grounded(sentence: str) -> bool:
    """True if sentence contains at least one tool tag word."""
    return any(rx.search(sentence) for rx in _TAG_REGEXES)


def hallucination_rate(text: str) -> float:
    """Fraction of sentences that mention NO tool name.

    Returns 0.0 for empty text (matches upstream behaviour).
    """
    sentences = split_sentences(text)
    if not sentences:
        return 0.0
    grounded = sum(1 for s in sentences if is_grounded(s))
    return round(1.0 - grounded / len(sentences), 3)


@dataclass
class HallucinationStats:
    mean: float
    median: float
    stdev: float
    ci_95_lo: float
    ci_95_hi: float
    n: int
    per_target: dict[str, float]


def aggregate_hallucination(per_target: dict[str, float]) -> HallucinationStats:
    """Descriptive statistics over the fixed benchmark.

    Returns 95% CI as a descriptive estimate (not an inferential claim).
    With n=20 targets, these CIs describe the variance across the benchmark,
    not statistical significance.
    """
    import math
    values = list(per_target.values())
    n = len(values)
    mean = statistics.mean(values)
    med = statistics.median(values)
    sd = statistics.stdev(values) if n > 1 else 0.0
    # 95% CI using normal approximation (descriptive only, n=20)
    se = sd / math.sqrt(n)
    return HallucinationStats(
        mean=round(mean, 4),
        median=round(med, 4),
        stdev=round(sd, 4),
        ci_95_lo=round(mean - 1.96 * se, 4),
        ci_95_hi=round(mean + 1.96 * se, 4),
        n=n,
        per_target=per_target,
    )
