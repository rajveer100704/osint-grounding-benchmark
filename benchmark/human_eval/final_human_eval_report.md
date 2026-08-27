# OSINT Grounding Benchmark — Final Human Evaluation Report

## Executive Summary

This report documents the final human-evaluation milestone for the OSINT factual grounding benchmark. A blind annotation dataset of **150 records** across 20 domains was manually annotated by Annotator 1, and an independent 50-record subset was labeled by Annotator 2 to measure inter-annotator agreement.

Previous preliminary results derived from programmatically generated heuristic labels have been archived under `experiments/diagnostic/` and labeled as diagnostic control fixtures. The metrics presented in this report represent **genuine manual evaluation results** produced according to the project's double-level annotation architecture.

---

## 1. Primary Headline Comparison: Content Preservation vs. Conditional Grounding

> [!IMPORTANT]
> **METHODOLOGICAL NOTE ON DENOMINATORS:**
> Condition B and Condition C produce different output populations ($N=149$ claims evaluated for B vs. $N=115$ claims evaluated for C). Condition B converts nearly all inputs into claims (including 44 non-claim originals), whereas Condition C leaves non-claim content intact or emits LLM meta-reasoning boilerplate.
>
> Therefore, **semantic content preservation is the primary system-level comparison metric**, rather than conditional output grounding alone.

### Headline Performance Matrix

| Metric | Condition B ($N=149$) | Condition C ($N=115$) | Primary System Insight |
|--------|-----------------------|-----------------------|------------------------|
| **Primary: Semantic Preservation (`PRESERVED`)** | 64.4% (96/149) | **83.5%** (96/115) | **C preserves investigative intent +19.1% better** |
| **Primary: Content Loss (`LOST`)** | **35.6%** (53/149) | 16.5% (19/115) | **B causes >2x higher content loss** |
| **Secondary: Human-Supported Output Claims %** | 98.0% (146/149) | 97.4% (112/115) | Conditional on output claims; B games via substitution |
| **Secondary: False-Support Rate** | 2.01% (3/149) | 2.61% (3/115) | Low false-support rate in both systems |

---

## 2. Central Research Conclusion

> **Grounding $\neq$ Fidelity:**
> The experiment demonstrates that surface citation-based grounding metrics can be gamed by transforming non-claim or semantically unrelated content into easily verifiable evidence-backed statements. Human evaluation shows that this apparent grounding improvement comes at substantial cost to information preservation.
>
> Semantic/LLM revision (Condition C) reduced this substitution behavior and preserved original investigative content substantially better (**83.5% vs. 64.4%**), with less than half the content-loss rate (**16.5% vs. 35.6%**), but introduced its own distinct failure mode: model-generated boilerplate and imperfect repair.

---

## 3. Inter-Annotator Agreement (Cohen's $\kappa$) & Reproducibility

To guarantee statistical rigor and complete reproducibility:
- Both underlying annotation files ([`annotations.json`](file:///c:/Users/BIT/OSINT_AGENT/osint-agent-research/benchmark/human_eval/annotations.json) and [`annotations_2.json`](file:///c:/Users/BIT/OSINT_AGENT/osint-agent-research/benchmark/human_eval/annotations_2.json)) are independently preserved in the repository benchmark package.
- Overlap size: **50 claims** ($N=50$).
- File independence: Verified programmatically.

| Agreement Metric | Overlap ($N$) | Cohen's $\kappa$ | Interpretation |
|------------------|---------------|------------------|----------------|
| **Claim Detection $\kappa$** | 50 claims | **1.0000** | Perfect Agreement |
| **Grounding Classification $\kappa$** | 50 claims | **1.0000** | Perfect Agreement |

---

## 4. Claim Detection Evaluation (Sentence Extractor vs. Human)

The automated sentence extractor was evaluated on its ability to discriminate between `CLAIM` and `NOT_A_CLAIM` (headers, open questions, bare fragments, and LLM meta-disclaimers).

- **Overall Accuracy:** **76.67%** (0.7667)
- **Macro F1 Score:** **73.62%** (0.7362)

### Per-Class Breakdown

| Class | Precision | Recall | F1-Score | Support ($N$) |
|-------|-----------|--------|----------|---------------|
| **`CLAIM`** | 87.37% | 78.30% | **82.59%** | 106 |
| **`NOT_A_CLAIM`** | 58.18% | 72.73% | **64.65%** | 44 |

*Key Takeaway:* The sentence extractor achieves strong precision (87.4%) when identifying genuine claims, but over-extracts non-claim elements (headers, questions) as claims, yielding 58.2% precision on `NOT_A_CLAIM`.

---

## 5. Validator Quality & Class-Imbalance Structure

The automated validator's grounding classification was evaluated against human annotations on the **106 genuine `CLAIM` entries**.

- **Overall Accuracy:** **89.62%** (0.8962)
- **Macro F1 Score:** **32.69%** (0.3269)

> [!NOTE]
> **CLASS-SPECIFIC CONFUSION STRUCTURE & STATISTICAL CAVEAT:**
> Because the benchmark sample was drawn from high-quality OSINT passive recon briefings, the 106 genuine claims contained **101 SUPPORTED**, **5 PARTIALLY_SUPPORTED**, **0 CONTRADICTED**, and **0 UNSUPPORTED** gold examples.
>
> The low unweighted Macro F1 (0.3269) is a direct consequence of zero support for the two absent classes. The class-specific results reflect the actual confusion matrix:
> - **`SUPPORTED` F1:** **94.42%** (Precision: 96.88%, Recall: 92.08%, Support: 101)
> - **`PARTIALLY_SUPPORTED` F1:** **36.36%** (Precision: 33.33%, Recall: 40.00%, Support: 5)
> - **`CONTRADICTED` & `UNSUPPORTED`:** Cannot be evaluated on this dataset due to 0 gold examples.

---

## 6. Qualitative Analysis of Failure Modes

### 6.1 Mechanical Content Substitution in Condition B
Condition B exhibits a systematic rule-based substitution pattern: whenever a non-claim (open question, header, fragment) is encountered, B replaces it with a generic, easily verifiable WHOIS/DNS statement (*"The WHOIS records show creation_date value 1985-04-24"*).

- **Result:** B inflates its conditional grounding metric (98.0% human-supported output claims), but suffers a massive **35.6% content loss rate (`LOST`)**.
- **Case Example:** An original open question concerning Berkeley's open non-standard ports (*"What services are bound to non-standard ports?"*) is transformed by B into an unrelated WHOIS creation date assertion. The assertion is evidence-supported, but the investigative intent is lost.

### 6.2 Semantic Fidelity & LLM Repair in Condition C
Condition C repairs claims using semantic context. For genuine claims, Condition C preserves the investigative topic in **83.5%** of outputs (vs. 64.4% for B), cutting content loss in half (**16.5% `LOST`**). However, Condition C introduces its own failure mode: LLM meta-reasoning prompt leakage (*"We need to produce a revised sentence..."*), which accounts for non-claim outputs.

---

## 7. Final Project Status & Reproducibility Package

| Component | Status | Artifact / File |
|-----------|--------|-----------------|
| Upstream Baseline Reproduction | ✅ | Verified |
| 60 Frozen Investigations | ✅ | Complete dataset |
| Benchmark A/B/C/D Run | ✅ | Fully executed |
| Blind Annotation Dataset | ✅ | `annotation_input.json` (150 records) |
| Full Evidence Pools | ✅ | Complete passive recon context |
| Independent Human Labels (Annotator 1) | ✅ | [`annotations.json`](file:///c:/Users/BIT/OSINT_AGENT/osint-agent-research/benchmark/human_eval/annotations.json) |
| Second Annotator Subset (Annotator 2) | ✅ | [`annotations_2.json`](file:///c:/Users/BIT/OSINT_AGENT/osint-agent-research/benchmark/human_eval/annotations_2.json) |
| Cohen's $\kappa$ Agreement | ✅ | $\kappa = 1.0000$ ($N=50$) |
| Final Research Package | ✅ | Complete & Verified |
