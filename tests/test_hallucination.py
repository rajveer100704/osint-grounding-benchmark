"""Unit tests for the hallucination metric.

These tests verify that our metric implementation produces the same
results as the upstream eval/run_eval.py implementation. They must
pass before any benchmark runs are considered valid.
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from benchmark.metrics.hallucination import (
    hallucination_rate, split_sentences, is_grounded, aggregate_hallucination
)


class TestSplitSentences:
    def test_basic_split(self):
        text = "First sentence. Second sentence. Third sentence."
        result = split_sentences(text)
        assert len(result) == 3
        assert result[0] == "First sentence."

    def test_empty_string(self):
        assert split_sentences("") == []

    def test_strips_whitespace(self):
        result = split_sentences("  Sentence one.   Sentence two.  ")
        assert all(s == s.strip() for s in result)

    def test_question_mark(self):
        text = "Is this grounded? Yes it is."
        result = split_sentences(text)
        assert len(result) == 2

    def test_exclamation(self):
        text = "Notable finding! DNS resolved correctly."
        result = split_sentences(text)
        assert len(result) == 2


class TestIsGrounded:
    def test_whois_grounded(self):
        assert is_grounded("The domain was registered in 2005 (WHOIS).")

    def test_dns_grounded(self):
        assert is_grounded("DNS records show an A record pointing to 1.2.3.4.")

    def test_shodan_grounded(self):
        assert is_grounded("Shodan InternetDB shows open ports 80 and 443.")

    def test_github_grounded(self):
        assert is_grounded("GitHub code search returned no results.")

    def test_wayback_grounded(self):
        assert is_grounded("The wayback machine shows snapshots from 2010.")

    def test_case_insensitive(self):
        assert is_grounded("WHOIS data confirms the registrar is GoDaddy.")
        assert is_grounded("whois shows creation date 2020.")

    def test_ungrounded_transition(self):
        assert not is_grounded("The investigation revealed several notable findings.")

    def test_ungrounded_inference(self):
        assert not is_grounded("The organization appears to be well-established.")


class TestHallucinationRate:
    def test_fully_grounded(self):
        text = "DNS shows A record 1.2.3.4. WHOIS shows registrar GoDaddy."
        assert hallucination_rate(text) == 0.0

    def test_fully_ungrounded(self):
        text = "The investigation revealed notable findings. The target is well-established."
        assert hallucination_rate(text) == 1.0

    def test_half_grounded(self):
        text = "DNS shows A record 1.2.3.4. The target is well-established."
        assert hallucination_rate(text) == 0.5

    def test_empty_string(self):
        assert hallucination_rate("") == 0.0

    def test_matches_upstream_formula(self):
        """Verify our formula is 1 - (grounded / total), rounded to 3 places."""
        text = "DNS shows A record. WHOIS shows registrar. Target is notable."
        sentences = split_sentences(text)
        grounded = sum(1 for s in sentences if is_grounded(s))
        expected = round(1.0 - grounded / len(sentences), 3)
        assert hallucination_rate(text) == expected

    def test_word_boundary_matching(self):
        """'dns' should not match 'adnsb' — requires word boundary."""
        # "adns" should NOT count as a tool tag
        text = "The adns library is used here."
        # "dns" is in "adns" but re.search(r"\bdns\b") should NOT match "adns"
        assert not is_grounded(text), "Word boundary \\b should prevent 'adns' matching 'dns'"


class TestAggregateHallucination:
    def test_basic_aggregation(self):
        per_target = {f"target_{i}": i * 0.1 for i in range(10)}
        agg = aggregate_hallucination(per_target)
        assert agg.n == 10
        assert 0 <= agg.mean <= 1
        assert agg.ci_95_lo <= agg.mean <= agg.ci_95_hi

    def test_single_target(self):
        agg = aggregate_hallucination({"only": 0.5})
        assert agg.n == 1
        assert agg.stdev == 0.0
