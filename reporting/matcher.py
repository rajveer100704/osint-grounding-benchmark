"""Evidence matchers.

ARCHITECTURE CONSTRAINT: similarity/tag scoring produces CANDIDATES,
not classifications. The validator makes the final entailment decision.

    Similarity → Candidates → Entailment validation → ValidationClass

This separation is a hard requirement. Setting similarity > threshold →
SUPPORTED directly would create the exact false-support problem we measure.

TagMatcher (Condition B)
------------------------
Matches claims to evidence rows using tool-name presence in the claim text.
Fast, deterministic, no external model. A sentence that mentions "DNS"
gets all DNS evidence rows as candidates.

SemanticMatcher (Conditions C & D)
------------------------------------
Extends TagMatcher with embedding-based similarity as an additional
candidate source. Uses sentence-transformers (all-MiniLM-L6-v2 by default)
for efficiency on free-tier hardware.

For every claim, SemanticMatcher:
  1. First applies TagMatcher (tag-based candidates always included).
  2. Then computes embedding similarity between claim text and each
     evidence value string.
  3. Adds evidence rows above SIMILARITY_THRESHOLD as additional candidates.
  4. Returns the merged candidate set and max_similarity score.

The validator then decides SUPPORTED/PARTIALLY_SUPPORTED/CONTRADICTED/UNSUPPORTED
from that candidate set. High similarity alone never produces SUPPORTED.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

from reporting.validator import MatchResult

_TOOL_TAGS = ("whois", "dns", "shodan", "github", "wayback")


class TagMatcher:
    """Condition B: tag-only candidate selection.

    A claim that mentions a tool name gets all evidence rows from that
    tool as candidates. A claim with no tool name gets an empty candidate
    set (UNSUPPORTED unless semantic matching adds rows).
    """

    SIMILARITY_THRESHOLD = 0.0  # tag-only: no similarity score

    def match(
        self,
        claim_text: str,
        claim_id: str,
        evidence_pool: list[dict[str, Any]],
    ) -> MatchResult:
        """Return candidates based on tool-name presence in claim text."""
        claim_lower = claim_text.lower()
        mentioned_tools = [
            t for t in _TOOL_TAGS
            if re.search(rf"\b{t}\b", claim_lower, re.I)
        ]
        tag_match = bool(mentioned_tools)

        if not mentioned_tools:
            return MatchResult(
                claim_id=claim_id,
                candidate_evidence=[],
                tag_match=False,
                max_similarity=0.0,
            )

        candidates = [
            row for row in evidence_pool
            if row.get("tool", "").lower() in mentioned_tools
        ]
        return MatchResult(
            claim_id=claim_id,
            candidate_evidence=candidates,
            tag_match=True,
            max_similarity=0.0,  # tag-only: no embedding score
        )


class SemanticMatcher(TagMatcher):
    """Conditions C & D: tag + embedding similarity.

    Inherits TagMatcher for the tag-based candidate pass.
    Adds evidence rows whose value embeddings are similar to the claim text.
    """

    SIMILARITY_THRESHOLD = 0.35  # tunable; start conservative

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self._model_name = model_name
        self._model = None           # lazy-loaded on first use
        self._cache: dict[str, Any] = {}  # embed cache: text -> vector

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self._model_name)

    def _embed(self, text: str):
        if text not in self._cache:
            self._load_model()
            self._cache[text] = self._model.encode(text, convert_to_tensor=False)
        return self._cache[text]

    def _cosine(self, a, b) -> float:
        import numpy as np
        a, b = np.array(a), np.array(b)
        denom = (np.linalg.norm(a) * np.linalg.norm(b))
        return float(np.dot(a, b) / denom) if denom > 0 else 0.0

    def match(
        self,
        claim_text: str,
        claim_id: str,
        evidence_pool: list[dict[str, Any]],
    ) -> MatchResult:
        """Tag candidates + semantic candidates, merged without duplicates."""
        # Step 1: tag-based candidates (always included)
        tag_result = super().match(claim_text, claim_id, evidence_pool)
        tag_ids = {id(r) for r in tag_result.candidate_evidence}

        # Step 2: embedding similarity candidates
        try:
            claim_vec = self._embed(claim_text)
            semantic_candidates = []
            max_sim = 0.0

            for row in evidence_pool:
                value = str(row.get("value", ""))
                if not value:
                    continue
                sim = self._cosine(claim_vec, self._embed(value))
                if sim > max_sim:
                    max_sim = sim
                if sim >= self.SIMILARITY_THRESHOLD and id(row) not in tag_ids:
                    semantic_candidates.append(row)
        except Exception:
            # Graceful degradation: fall back to tag-only if embedding fails
            return tag_result

        all_candidates = tag_result.candidate_evidence + semantic_candidates
        return MatchResult(
            claim_id=claim_id,
            candidate_evidence=all_candidates,
            tag_match=tag_result.tag_match,
            max_similarity=round(max_sim, 4),
        )
