"""Unit tests for ClaimValidator."""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from reporting.validator import ClaimValidator, ValidationClass, MatchResult


class TestClaimValidator:
    def setup_method(self):
        self.validator = ClaimValidator()

    def test_unsupported_when_no_candidates(self):
        match = MatchResult(
            claim_id="claim_1",
            candidate_evidence=[],
            tag_match=False,
            max_similarity=0.0
        )
        res = self.validator.validate("The target is well known.", "claim_1", match)
        assert res.classification == ValidationClass.UNSUPPORTED
        assert res.relevance_score == 0.0

    def test_supported_when_entailment_high(self):
        evidence = [{"tool": "dns", "kind": "A_record", "value": "192.168.1.1", "source": "dns"}]
        match = MatchResult(
            claim_id="claim_2",
            candidate_evidence=evidence,
            tag_match=True,
            max_similarity=0.8
        )
        res = self.validator.validate("DNS A record is 192.168.1.1", "claim_2", match)
        assert res.classification == ValidationClass.SUPPORTED
        assert res.matched_evidence == evidence

    def test_partially_supported_when_low_entailment(self):
        evidence = [{"tool": "dns", "kind": "A_record", "value": "192.168.1.1", "source": "dns"}]
        match = MatchResult(
            claim_id="claim_3",
            candidate_evidence=evidence,
            tag_match=True,
            max_similarity=0.4
        )
        res = self.validator.validate("DNS shows European infrastructure hosting.", "claim_3", match)
        assert res.classification == ValidationClass.PARTIALLY_SUPPORTED

    def test_contradicted_when_status_conflicts(self):
        evidence = [{"tool": "whois", "kind": "status", "value": "expired 2024", "source": "whois"}]
        match = MatchResult(
            claim_id="claim_4",
            candidate_evidence=evidence,
            tag_match=True,
            max_similarity=0.7
        )
        res = self.validator.validate("The domain is currently active (WHOIS).", "claim_4", match)
        assert res.classification == ValidationClass.CONTRADICTED

