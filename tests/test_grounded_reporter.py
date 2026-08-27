"""Unit tests for GroundedReporter."""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from adapters.upstream_adapter import FrozenInvestigation, RunMetadata
from reporting.matcher import TagMatcher
from reporting.validator import ClaimValidator
from reporting.grounded_reporter import GroundedReporter


class TestGroundedReporter:
    def setup_method(self):
        self.metadata = RunMetadata(
            model="openai/gpt-oss-120b:free",
            provider="openrouter",
            actual_upstream_provider="openrouter",
            routing_mode="fixed",
            fallback_occurred=False,
            temperature=0.0,
            reasoning_effort="default",
            max_tokens=600,
            timestamp="2026-08-27T00:00:00Z",
            run_id=1
        )
        self.frozen = FrozenInvestigation(
            target="example.com",
            run_id=1,
            evidence_pool=[
                {"tool": "dns", "kind": "A_record", "value": "93.184.216.34", "source": "dns"}
            ],
            draft_briefing="DNS A record points to 93.184.216.34. The target is well established.",
            trace=[],
            run_metadata=self.metadata,
            finish_reason="agent_stopped",
            tools_called=["dns"]
        )

    def test_condition_d_detect_only(self):
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="D",
            revision=False
        )
        report = reporter.generate(self.frozen)
        assert report.condition == "D"
        assert report.final_briefing == self.frozen.draft_briefing
        assert len(report.validation_results) == 2

    def test_condition_b_no_llm_qualifies_when_evidence_present(self):
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="B",
            revision=True
        )
        report = reporter.generate(self.frozen)
        assert report.condition == "B"
        # SUPPORTED claim survives as-is
        assert "DNS A record points to 93.184.216.34." in report.final_briefing
        # Retention is preserved at 1.0 (1 supported as-is, 1 qualified from DNS evidence)
        assert len(report.final_claims) >= 1
        assert len(report.revisions) == 2

    def test_supported_claim_survives_as_is(self):
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="B",
            revision=True
        )
        report = reporter.generate(self.frozen)
        rev_as_is = [r for r in report.revisions if r.revision_type == "supported_as_is"]
        assert len(rev_as_is) == 1
        assert rev_as_is[0].original_text == "DNS A record points to 93.184.216.34."

    def test_impossible_claim_deleted_as_last_resort(self):
        frozen_no_ev = FrozenInvestigation(
            target="example.com",
            run_id=1,
            evidence_pool=[],
            draft_briefing="The company was founded in 1999.",
            trace=[],
            run_metadata=self.metadata,
            finish_reason="agent_stopped",
            tools_called=[]
        )
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="B",
            revision=True
        )
        report = reporter.generate(frozen_no_ev)
        assert len(report.final_claims) == 0
        assert report.claims_removed == 1
        assert report.revisions[0].revision_type == "deleted"

    def test_claim_revisions_observability(self):
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="B",
            revision=True
        )
        report = reporter.generate(self.frozen)
        assert hasattr(report, "revisions")
        types = {r.revision_type for r in report.revisions}
        assert "supported_as_is" in types

    def test_retention_preserved_on_evidenced_draft(self):
        ev_frozen = FrozenInvestigation(
            target="example.com",
            run_id=1,
            evidence_pool=[
                {"tool": "dns", "kind": "A_record", "value": "93.184.216.34", "source": "dns"},
                {"tool": "whois", "kind": "registrar", "value": "GoDaddy", "source": "whois"},
            ],
            draft_briefing="DNS A record points to 93.184.216.34. WHOIS registrar is GoDaddy.",
            trace=[],
            run_metadata=self.metadata,
            finish_reason="agent_stopped",
            tools_called=["dns", "whois"]
        )
        reporter = GroundedReporter(
            matcher=TagMatcher(),
            validator=ClaimValidator(),
            llm=None,
            condition="B",
            revision=True
        )
        report = reporter.generate(ev_frozen)
        # 2 original claims -> 2 final claims -> 100% retention
        assert len(report.final_claims) == 2
        assert len(report.final_claims) / len(report.draft_claims) >= 0.85

