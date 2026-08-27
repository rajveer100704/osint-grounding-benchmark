"""Unit tests for the SentenceExtractor."""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from reporting.extractor import SentenceExtractor, Claim


class TestSentenceExtractor:
    def setup_method(self):
        self.ex = SentenceExtractor()

    def test_one_claim_per_sentence(self):
        text = "DNS shows A record. WHOIS shows registrar."
        claims = self.ex.extract(text, target="test.com", run_id=1)
        assert len(claims) == 2

    def test_claim_ids_are_stable(self):
        text = "First sentence. Second sentence."
        claims = self.ex.extract(text, target="nist.gov", run_id=1)
        assert claims[0].id == "nist.gov_1_000"
        assert claims[1].id == "nist.gov_1_001"

    def test_inferred_tags_populated(self):
        text = "DNS A record points to 1.2.3.4."
        claims = self.ex.extract(text, target="test.com", run_id=1)
        assert "dns" in claims[0].inferred_tags

    def test_no_tags_when_none_mentioned(self):
        text = "The investigation found notable results."
        claims = self.ex.extract(text, target="test.com", run_id=1)
        assert claims[0].inferred_tags == []
        assert not claims[0].is_already_grounded

    def test_already_grounded_flag(self):
        text = "WHOIS confirms registration in 2005."
        claims = self.ex.extract(text, target="test.com", run_id=1)
        assert claims[0].is_already_grounded

    def test_extraction_method(self):
        text = "DNS shows one result."
        claims = self.ex.extract(text, target="test.com", run_id=1)
        assert claims[0].extraction_method == "sentence"

    def test_empty_text_returns_empty_list(self):
        claims = self.ex.extract("", target="test.com", run_id=1)
        assert claims == []

    def test_multiple_tags_in_one_sentence(self):
        text = "WHOIS and DNS both confirm the target is nist.gov."
        claims = self.ex.extract(text, target="nist.gov", run_id=1)
        assert "whois" in claims[0].inferred_tags
        assert "dns" in claims[0].inferred_tags
