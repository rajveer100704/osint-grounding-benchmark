"""Unit tests for evidence matchers (TagMatcher and SemanticMatcher)."""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from reporting.matcher import TagMatcher, MatchResult


class TestTagMatcher:
    def setup_method(self):
        self.matcher = TagMatcher()
        self.evidence_pool = [
            {"tool": "whois", "kind": "registrar", "value": "GoDaddy LLC", "source": "whois_tool"},
            {"tool": "dns", "kind": "A_record", "value": "192.168.1.1", "source": "dns_tool"},
            {"tool": "shodan", "kind": "open_port", "value": "80", "source": "shodan_tool"},
        ]

    def test_tag_match_found(self):
        claim_text = "The DNS A record points to 192.168.1.1."
        result = self.matcher.match(claim_text, "test_001", self.evidence_pool)
        assert result.tag_match is True
        assert len(result.candidate_evidence) == 1
        assert result.candidate_evidence[0]["tool"] == "dns"

    def test_no_tag_match(self):
        claim_text = "The target appears to be well-established."
        result = self.matcher.match(claim_text, "test_002", self.evidence_pool)
        assert result.tag_match is False
        assert len(result.candidate_evidence) == 0

    def test_multiple_tag_matches(self):
        claim_text = "WHOIS and DNS both provide domain records."
        result = self.matcher.match(claim_text, "test_003", self.evidence_pool)
        assert result.tag_match is True
        assert len(result.candidate_evidence) == 2
        tools = {r["tool"] for r in result.candidate_evidence}
        assert "whois" in tools
        assert "dns" in tools
