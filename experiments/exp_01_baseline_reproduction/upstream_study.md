# Upstream Architecture Study
*Completed during Phase 1 — read before any implementation.*

## Hallucination Metric — Exact Definition (CRITICAL)

Source: `eval/run_eval.py:51-63` and `eval/consolidate.py:28-40`

```python
_TOOL_TAGS = ("whois", "dns", "shodan", "github", "wayback")
_TAG_REGEXES = [re.compile(rf"\b{t}\b", re.I) for t in _TOOL_TAGS]

def _hallucination_rate(final_report: str) -> float:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", final_report)
                  if s.strip()]
    if not sentences:
        return 0.0
    grounded = 0
    for s in sentences:
        if any(rx.search(s) for rx in _TAG_REGEXES):
            grounded += 1
    return round(1.0 - grounded / len(sentences), 3)
```

**What this means for the experiment:**
- Unit of measurement: **sentence** (split on `.!?` followed by whitespace)
- A sentence is "grounded" if it contains ANY of the 5 tool names (case-insensitive, word boundary)
- Hallucination rate = fraction of sentences with NO tool name
- This is an automated proxy, not true hallucination detection (the upstream says so explicitly)
- Our primary experiment MUST use this exact metric for comparability

**Our `SentenceExtractor` must use the identical `re.split(r"(?<=[.!?])\s+", ...)` logic.**

---

## State Schema (`agent/state.py`)

```
AgentState (TypedDict, total=False)
│
├── Run context (set once)
│   ├── target: str
│   ├── budget: int          # max iterations (default 10 from CLI)
│   └── iteration: int
│
├── Agent loop
│   ├── phase: "plan"|"call"|"observe"|"decide"|"done"
│   ├── plan: str
│   ├── chosen_tool: str|None
│   └── last_observation: str
│
├── Accumulators (grow each call)
│   ├── tools_called: list[str]
│   ├── evidence: list[dict]    # serialised Evidence.to_dict()
│   ├── trace: list[str]
│   └── elapsed_ms_per_tool: dict[str, int]
│
└── Terminal (set by node_done)
    ├── final_report: str       # markdown briefing — OUR TARGET
    └── finish_reason: str
```

**What enters `node_done`**: the entire accumulated state with `evidence` as `list[dict]`
**What leaves `node_done`**: `final_report` (markdown string) written by REPORTER prompt

**Implication for adapter**: our `FrozenInvestigation` must capture `state["evidence"]` (list of dicts) and `state["final_report"]` (the draft briefing).

---

## Evidence Model (`memory/evidence.py`)

```python
@dataclass
class Evidence:
    tool: str         # "whois"|"dns"|"shodan"|"github"|"wayback"
    target: str
    kind: str         # e.g. "registrar", "A_record", "open_port"
    value: str        # the actual finding value (what gets cited)
    source: str       # URL or library name
    detail: str = ""
    confidence: float = 0.95  # github overridden to 0.65 in __post_init__

    @property
    def fingerprint(self) -> str:
        # SHA-256 of "tool|kind|value", first 12 hex chars
        # Dedup: same tool+kind+value = same row, regardless of target/source
```

**Deduplication**: fingerprint is computed from `tool|kind|value` only. Same finding from same tool = one row, even if source URL differs.

**Confidence levels**:
- Primary source (WHOIS, DNS, Shodan): 0.95
- Pattern-based (GitHub dork): 0.65

---

## Scratchpad (`memory/scratchpad.py`)

The single object the agent reads back to itself each turn.

- `add_evidence(items)` → deduplicates by fingerprint, returns count of *new* rows
- `summary_for_prompt()` → the exact string injected into DECIDER prompt; shows last 8 evidence rows, keeps under ~2 KB
- `recent_trace(n=6)` → last 6 trace entries only (keeps prompt small)

**Key insight**: the scratchpad is ephemeral — rebuilt from `AgentState["evidence"]` at each turn. The durable record is in `AgentState`.

---

## Prompt Architecture (`agent/prompts.py`)

Three prompts, one per node:

| Prompt | Node | Output | Max tokens |
|--------|------|--------|-----------|
| PLANNER | node_plan | One paragraph investigation plan | 180 |
| DECIDER | node_decide | `{"tool": "...", "rationale": "..."}` JSON | 120 |
| REPORTER | node_done | Markdown briefing | 600 |

**REPORTER constraints (verbatim)**:
- "Use ONLY the evidence rows provided below. Do not invent findings, infer attribution, or speculate beyond what is in the evidence."
- "Cite every claim by its tool, e.g. '(WHOIS)' or '(Shodan IDB)'."
- "If the evidence is sparse, say so explicitly."
- "Keep the briefing under 250 words."

**The hallucination problem**: The prompt says cite by tool name. The metric checks for tool name in each sentence. But the LLM can write sentences that DON'T contain tool names — e.g. transition sentences, section headers, or inferential claims.

---

## Graph (`agent/graph.py`)

```
__start__ → plan → decide → {call | done}
                    ↑           |
                    └── observe ←┘ (if call)
done → END
```

**Termination conditions** (in order of priority):
1. `iteration >= budget` in `node_decide` → goes to `done` with `finish_reason="budget_exhausted"`
2. LLM returns `{"tool": "stop", ...}` → goes to `done` with `finish_reason="agent_stopped"`
3. All 5 tools called at least once AND LLM says stop → `finish_reason="covered_all_tools"`
4. Decider returns unparseable response → treated as stop

**Tool execution**: ThreadPoolExecutor with `max_workers=1`, `timeout=60.0s`. Errors are caught in the result, not raised — keeps agent alive when a tool is unavailable.

**Evidence cap**: `_evidence_block()` caps at 80 rows for the reporter prompt, even if more were collected.

---

## Output / Formatter (`output/formatter.py`)

JSON report schema (schema_version=1):

```json
{
  "schema_version": 1,
  "generated_at": "ISO-8601",
  "operator_authority": "...",
  "run": { "target", "provider", "model", "budget", "iterations", "elapsed_s" },
  "summary": { "coverage", "tools_called", "evidence_count", "finish_reason", "elapsed_ms_per_tool" },
  "evidence": [ ... Evidence.to_dict() rows ... ],
  "trace": [ ... ],
  "final_report": "... markdown ..."
}
```

**`final_report`** is what we feed our reporting pipeline as the `draft_briefing`.
**`evidence`** is what we use as the `evidence_pool`.

---

## Eval CLI (`eval/run_eval.py`)

**CLI flags (confirmed from source, not assumed)**:
```
--provider TEXT       [default: openrouter]
--model TEXT          [default: None — uses LLM class default]
--budget INT          [default: 10]
--output-dir PATH     [default: results/eval/]
--limit INT           [default: 0 = all]
--skip-existing BOOL  [default: False]
--authority TEXT      [default: long research authority string]
```

**`--model` DOES exist** (line 69). Use: `--model openai/gpt-oss-120b:free`

**Output per target**: `{target}.json` + `{target}.md` in `output-dir`

**The `hallucination_rate` in the CSV** is computed inline by `_hallucination_rate()` — identical to `consolidate.py`'s function. Both use the same regex.

---

## 20 Benchmark Targets

| Target | Category |
|--------|----------|
| nist.gov | gov-research |
| nasa.gov | gov-research |
| noaa.gov | gov-research |
| cisa.gov | gov-cyber |
| fbi.gov | gov-law-enforcement |
| mit.edu | edu-tier1 |
| stanford.edu | edu-tier1 |
| harvard.edu | edu-tier1 |
| berkeley.edu | edu-tier1 |
| ox.ac.uk | edu-uk |
| github.com | tech-platform |
| gitlab.com | tech-platform |
| cloudflare.com | tech-infra |
| mozilla.org | ngo-tech |
| wikipedia.org | ngo-knowledge |
| torproject.org | ngo-privacy |
| owasp.org | ngo-security |
| ietf.org | standards |
| iana.org | standards |
| example.com | rfc-reserved |

---

## What Is NOT Tested (from `tests/` review)

- Tool success under real API conditions (mocked in `test_tools_mock.py`)
- Hallucination rate at the report level (no test for `_hallucination_rate`)
- Claim-level evidence grounding (no test)
- The REPORTER prompt output quality (no assertion on briefing content)
- Semantic correctness of evidence matching (not measured)

**These gaps are exactly where our contribution lives.**

---

## Predicted Failure Modes (Before Building the Pipeline)

Based on reading REPORTER_SYSTEM prompt and the metric:

1. **Transition sentences**: "The investigation revealed several notable findings." — No tool name, scores as hallucinated. Our extractor will catch this; it's trivially fixable (remove or prefix with tool name).

2. **Open questions section**: Questions like "What is the ownership structure of X?" may not cite tools. These should score as UNSUPPORTED but are not factually wrong.

3. **Inferential claims**: "The organization appears to be well-established" — true but not directly from any evidence row. Will score UNSUPPORTED; revision should either ground it or remove it.

4. **Over-extension**: "DNS shows IP in US range" → model writes "The organization operates from North America." Topically related but not entailed — PARTIALLY_SUPPORTED.

5. **GitHub and Wayback failures**: 0/20 and 7/20 success means many investigations have no GitHub or Wayback evidence. The reporter may still write sentences that would need these tools to be grounded — guaranteeing UNSUPPORTED classifications for those targets.
