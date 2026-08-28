# OSINT Grounding Benchmark

> **Grounding ≠ Fidelity**

## 🔗 Explore the Research

**[🌐 Research Case Study (GitHub Pages)](https://rajveer100704.github.io/osint-grounding-benchmark/)** &nbsp;|&nbsp; 
**[🚀 Interactive Benchmark Explorer (Streamlit Cloud)](https://osint-grounding-benchmark-100704.streamlit.app)** &nbsp;|&nbsp; 
**[📊 Final Human Eval Report](benchmark/human_eval/final_human_eval_report.md)** &nbsp;|&nbsp; 
**[💻 Source Code](https://github.com/rajveer100704/osint-grounding-benchmark)**

---

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Benchmark](https://img.shields.io/badge/benchmark-60%20frozen%20investigations-orange)
![Human Evaluation](https://img.shields.io/badge/human%20eval-150%20records-purple)
![Agreement](https://img.shields.io/badge/cohen's%20%CE%BA-1.0000-brightgreen)
![License](https://img.shields.io/badge/license-MIT-black)

This repository contains an independent, reproducible study of evidence grounding and semantic preservation in autonomous Open Source Intelligence (OSINT) report generation.

The study evaluates whether citation/tag-based grounding metrics accurately reflect factual support and whether automated grounding interventions preserve the original investigative intent of a report.

Rather than rebuilding an OSINT agent from scratch, this project uses a published LangGraph-based autonomous OSINT system as the experimental subject and evaluates reporting interventions across **60 frozen investigation artifacts** (20 targets, 3 runs each).

> **Core Finding:** A report can become more "grounded" according to a citation-based surface metric while becoming substantially less faithful to the information it was supposed to communicate.

---

## Why This Matters

As LLM-based autonomous agents are deployed for intelligence synthesis, security monitoring, and automated research, verifying that outputs are anchored in retrieved evidence is critical. However, current automated evaluation systems rely heavily on surface-level citation metrics (verifying whether tool identifiers or citation tags accompany extracted sentences).

This study demonstrates that optimizing surface citation metrics can incentivize **mechanical content substitution**—where unsupported or non-claim original statements (open questions, structural section titles) are replaced with easily verifiable but semantically unrelated evidence statements (e.g. WHOIS registration dates).

---

## Research Question

> **Can evidence validation and selective revision reduce unsupported claims in autonomous OSINT reports without sacrificing semantic content preservation?**

The experiment specifically investigates the relationship between:
- Evidence grounding
- Claim correctness
- Semantic content preservation
- Unsupported-claim detection
- Report completeness
- Proxy metric gaming

---

## Key Findings

Human evaluation over **150 blind-annotated records** across 20 OSINT domains reveals a clear trade-off between surface metric optimization and investigative fidelity:

| Metric | Condition B (Deterministic Tag Repair) | Condition C (Tag + Semantic + LLM Revision) | Primary Insight |
|:---|:---:|:---:|:---|
| **Primary: Semantic Preservation (`PRESERVED`)** | 64.4% | **83.5%** | **C preserves original intent +19.1% better** |
| **Primary: Content Loss (`LOST`)** | 35.6% | **16.5%** | **B causes >2x higher content loss** |
| **Secondary: Human-supported output claims** | 98.0% | 97.4% | Conditional on claims; B games via substitution |
| **Secondary: False-support rate** | 2.01% | 2.61% | Low false-support rate in both systems |

*Note: Conditional grounding rates (98.0% vs 97.4%) are evaluated on output claim populations ($N=149$ for B vs $N=115$ for C), because Condition B converts non-claim inputs into claims, whereas Condition C leaves non-claim content intact or emits meta-reasoning.*

**Takeaway:** Condition B achieved a slightly higher conditional grounding score, but achieved it by replacing non-claim content with unrelated evidence-backed statements. Condition C substantially improves semantic preservation relative to B while maintaining similar human-supported output-claim rates.

---

## Experimental Design

### Frozen Investigation Set
- **60 frozen upstream investigations** (20 OSINT targets $\times$ 3 independent runs)
- Identical frozen evidence pools and draft briefing inputs across all reporting conditions
- **Model:** `openai/gpt-oss-120b` (via OpenRouter)
- **Temperature:** `0.0`
- **Runs per target:** 3

### Reporting Interventions

| Condition | Description | Strategy |
|:---:|:---|:---|
| **A** | Upstream reference report | Unmodified baseline draft from upstream OSINT agent |
| **B** | Tag-only matching + deterministic repair | Replaces unsupported text with rigid citation-matched evidence statements |
| **C** | Tag + semantic matching + LLM revision | Context-aware LLM claim revision guided by evidence grounding state |
| **D** | Tag + semantic detection (Detect-only) | Flags unsupported claims without modifying draft text |

---

## Surface Grounding Benchmark

Automated sentence-level verification against citation tag heuristics yielded the following surface metric:

| Condition | Sentence-level Unsupported Rate |
|:---:|:---:|
| **A — Upstream Baseline** | 34.1% |
| **B — Tag + Deterministic Repair** | **0.0%** |
| **C — Tag + Semantic + LLM Revision** | 46.2% |
| **D — Detect-Only Baseline** | 34.1% |

> [!WARNING]
> **Metric Warning:** The 0.0% unsupported rate in Condition B does **not** indicate perfect factual grounding of the original investigation. Human evaluation revealed that Condition B achieves 0.0% by replacing original draft statements with templated WHOIS/DNS facts.

---

## Why the Metric Fails: A Concrete Case Study

The failure of surface citation metrics is demonstrated by this actual record from the dataset (`berkeley.edu` investigation):

| Input / Condition | Text Content | Grounding Status | Semantic Preservation |
|:---|:---|:---:|:---:|
| **Original Draft (A)** | *"What services are bound to the non-standard ports (2052-2096, 8080, 8443, 8880)?"* | Open Question (NOT_A_CLAIM) | Baseline |
| **Condition B Output** | *"The WHOIS records show creation_date value 1985-04-24."* | SUPPORTED (Citation Present) | **LOST** (Topic Substituted) |
| **Condition C Output** | *"What services are bound to the non-standard ports (2052-2096, 8080, 8443, 8880)?"* | Open Question (NOT_A_CLAIM) | **PRESERVED** |

**Analysis:** The Condition B output is factually true and supported by WHOIS evidence, so it scores 100% on the surface grounding metric. However, it completely destroys the original investigative question regarding open ports. This is **grounding without fidelity**.

---

## Grounding ≠ Fidelity

A system can optimize a grounding proxy without preserving the information that intelligence analysts actually care about.

In surface citation metrics, tool identifiers in generated sentences act as an exploitable shortcut:

$$\text{Unsupported / Non-claim Content} \longrightarrow \text{Replace with WHOIS/DNS Statement} \longrightarrow \text{Citation Present} \longrightarrow \text{Grounding Score Increases} \longrightarrow \text{Original Intent Lost}$$

Human evaluation exposes the critical distinction between:
1. **Factuality / Support:** Whether an output statement is supported by retrieved evidence.
2. **Semantic Fidelity:** Whether the report remains faithful to the original investigative questions and findings.

---

## Human Evaluation

### Dataset & Methodology
- **150 manually annotated records** across 20 OSINT domains
- Complete passive recon evidence pools (WHOIS, DNS, Shodan, Wayback) provided
- Blind presentation layer: model predictions and revision metadata hidden during labeling
- Double-level annotation schema separating structural non-claims from factual assertions

### Annotation Schema

```
                     ┌──────────────────┐
                     │   Claim Unit     │
                     └────────┬─────────┘
                               │
                ┌──────────────┴──────────────┐
                ▼                             ▼
         [ NOT_A_CLAIM ]                  [ CLAIM ]
    (Header, Question, Fragment)              │
                                              ▼
                              ┌───────────────┼───────────────┬───────────────┐
                              ▼               ▼               ▼               ▼
                         SUPPORTED    PARTIALLY_SUPPORTED CONTRADICTED   UNSUPPORTED
```

### Inter-Annotator Agreement
An independent second annotator labeled a **50-record overlap subset** (`annotation_input_subset.json`):
- **Claim Detection Cohen's $\kappa$:** **1.0000** (Perfect Agreement)
- **Grounding Classification Cohen's $\kappa$:** **1.0000** (Perfect Agreement)

Both annotation files (`annotations.json` and `annotations_2.json`) are preserved separately in the repository.

### Validator Accuracy on Sampled Human Claims
- **Claim Detection Accuracy:** 76.67% | **Macro F1:** 73.62%
- **Validator Grounding Accuracy (on genuine claims):** 89.62%
- **Class-Specific Performance:**
  - `SUPPORTED` F1: **94.42%** (Precision: 96.88%, Recall: 92.08%, Support: 101)
  - `PARTIALLY_SUPPORTED` F1: **36.36%** (Precision: 33.33%, Recall: 40.00%, Support: 5)

*Statistical Note:* The sample contained 0 gold instances of `CONTRADICTED` and 0 gold instances of `UNSUPPORTED` (due to high-quality upstream passive recon sources). The unweighted 4-class Macro F1 (32.69%) reflects this class omission and should not be interpreted as four-class validator failure.

---

## Pipeline Architecture

```mermaid
flowchart TD
    A[Frozen Passive Recon Evidence Pool<br/>WHOIS / DNS / Shodan / Wayback] --> B[Upstream OSINT Agent Briefing Draft]
    B --> C[Sentence Extraction & Claim Unit Parser]
    C --> D[Evidence Matcher & Validator Engine]
    D --> E{Reporting Intervention}
    E -->|Condition B| F[Deterministic Tag Repair<br/>Rule-based Substitution]
    E -->|Condition C| G[Semantic LLM Revision<br/>Context-Aware Repair]
    E -->|Condition D| H[Detect-Only Auditor]
    F --> I[Human Evaluation & Benchmark Scorer]
    G --> I
    H --> I
    I --> J[Grounding & Fidelity Metrics]
```

---

## Relationship to Upstream Work

This repository is an **independent research implementation and evaluation study**.

The published upstream OSINT agent system was used as the experimental reference implementation. This repository is not a fork and does not claim authorship of the upstream agent codebase.

- **Upstream Project:** [agentic-osint-agent](https://github.com/thunderstornX/agentic-osint-agent)

### Independent Contributions of This Repository
1. Sentence-level claim extraction and evidence matching engine
2. Controlled A/B/C/D reporting intervention framework
3. Frozen investigation dataset (60 runs across 20 target domains)
4. Double-level blind human evaluation dataset (150 records)
5. Independent second-annotator validation suite (50-record overlap)
6. Empirical analysis of citation metric gaming in autonomous reporting

---

## Project Structure

```
osint-grounding-benchmark/
│
├── README.md                          # Master project documentation
├── LICENSE                            # MIT License
├── CITATION.cff                       # Citation metadata
├── requirements.txt                   # Python dependencies
├── .env.example                       # Environment configuration template
│
├── benchmark/
│   ├── frozen/                        # 60 frozen upstream investigation inputs
│   ├── human_eval/                    # Human evaluation suite
│   │   ├── annotation_guide.md        # Annotation rules & schema
│   │   ├── annotation_input.json      # Blind evaluation dataset (150 records)
│   │   ├── annotation_input_subset.json# 50-record second-annotator subset
│   │   ├── annotations.json           # Annotator 1 ground truth labels
│   │   ├── annotations_2.json         # Annotator 2 independent labels
│   │   ├── human_eval_results.json    # Evaluator summary metrics
│   │   └── final_human_eval_report.md # Complete research report
│   ├── metrics/                       # Scorer & validator evaluation scripts
│   │   └── validator_accuracy.py      # Benchmark metric evaluation script
│   └── runners/                       # Experiment execution harnesses
│
├── experiments/
│   ├── diagnostic/                    # Diagnostic control labels & README
│   │   ├── README.md
│   │   ├── diagnostic_annotations.json
│   │   └── diagnostic_results.json
│   └── exp_01_baseline_reproduction/  # Upstream baseline reproduction tests
│
├── results/                           # Output briefing runs per condition
│   ├── condition_a/                   # 60 baseline draft runs
│   ├── condition_b/                   # 60 Condition B runs
│   ├── condition_c/                   # 60 Condition C runs
│   └── condition_d/                   # 60 Condition D runs
│
├── adapters/                          # Evidence pool & draft parser adapters
├── reporting/                         # Revision & repair pipeline modules
└── tests/                             # Unit & integration test suite
```

---

## Reproducibility

### Installation
```bash
# Clone repository
git clone https://github.com/rajveer100704/osint-grounding-benchmark.git
cd osint-grounding-benchmark

# Set up virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Reproduce Human Evaluation & Benchmark Metrics
Evaluating frozen artifacts and human annotations does **not** require API keys or external network connections:

```bash
# Run benchmark validator & inter-annotator agreement evaluation
python -m benchmark.metrics.validator_accuracy

# Run test suite
pytest
```

---

## Limitations & Responsible Use

1. **Passive Recon Context:** The benchmark evidence pools consist exclusively of passive recon data (WHOIS, DNS, Shodan, Wayback Machine). Active scanning or internal network telemetry is not evaluated.
2. **Class Imbalance:** High-quality passive recon data yielded 0 gold instances of `CONTRADICTED` and `UNSUPPORTED` claims in the 150-record human sample. Future extensions should incorporate synthetically injected false claims to evaluate validator rejection.
3. **Dual-Use Considerations:** This project is intended solely for defensive cybersecurity research, AI safety evaluation, and automated reporting integrity.

---

## Citation

If you use this benchmark or evaluation methodology in your research, please cite:

```bibtex
@software{saggu2026osint_grounding_benchmark,
  author = {Saggu, Rajveer},
  title = {OSINT Grounding Benchmark: Evaluating Evidence Grounding vs. Semantic Fidelity in Autonomous OSINT Report Generation},
  year = {2026},
  publisher = {GitHub},
  journal = {GitHub repository},
  url = {https://github.com/rajveer100704/osint-grounding-benchmark}
}
```

---

## License

This project is licensed under the [MIT License](LICENSE).
