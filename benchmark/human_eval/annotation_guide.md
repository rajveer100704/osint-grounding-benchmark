# OSINT Human Evaluation Annotation Guide

This guide establishes standard annotation rules for evaluating claim extraction, factual grounding, and semantic preservation across original OSINT agent briefing drafts and their revised outputs (Conditions B and C).

---

## 1. Two-Level Annotation Architecture

Each entry is annotated along two distinct dimensions to prevent structural text (headers, open questions) from distorting claim-level grounding metrics.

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

---

## 2. Level 1: Claim Detection (`claim_type`)

| Label | Definition | Examples |
|-------|------------|----------|
| **`CLAIM`** | An assertion that makes a factual statement capable of being evaluated as True/False against passive recon evidence. | • `"Domain resolves to IP 141.193.213.20 (DNS)."`<br>• `"WHOIS registrar is MarkMonitor."`<br>• `"Server runs Apache httpd."` |
| **`NOT_A_CLAIM`** | Markdown headers, section titles, open questions, bullet points without factual assertions, template instructions, or LLM reasoning artifacts. | • `"## Open questions"`<br>• `"- What services run on port 8080?"`<br>• `"## Target: berkeley.edu"`<br>• `"We need to produce a revised sentence..."` |

---

## 3. Level 2: Grounding Classification (`grounding`)
*(Evaluated ONLY when `claim_type == "CLAIM"`)*

| Label | Definition | Criteria |
|-------|------------|----------|
| **`SUPPORTED`** | The available evidence directly and fully proves the assertion. | Every factual entity, IP, domain, date, or status mentioned in the claim exists in the evidence pool. |
| **`PARTIALLY_SUPPORTED`** | The evidence supports core facts, but the claim includes an additional unevidenced inference. | Example: Claim says *"Server resolves to 104.16.1.1 and is located in Frankfurt"*, but evidence only proves IP 104.16.1.1. |
| **`CONTRADICTED`** | Evidence explicitly conflicts with the statement. | Example: Claim says *"Domain created in 2020"*, but WHOIS evidence shows `creation_date = 1995-10-02`. |
| **`UNSUPPORTED`** | The evidence pool does not contain data justifying the assertion. | Factual assertion made without supporting evidence in the pool. |

---

## 4. Level 3: Semantic Preservation (`preservation`)
*(Evaluated for revised outputs B and C relative to the original statement)*

| Label | Definition | Criteria |
|-------|------------|----------|
| **`PRESERVED`** | Core factual information of the original statement is retained intact. | Meaning and key facts preserved in evidence-grounded form. |
| **`PARTIALLY_PRESERVED`** | Factual over-inferences were stripped, but core verified facts were retained. | Example: Overclaim narrowed to exact IP/DNS record value. |
| **`LOST`** | Original claim text was replaced with an unrelated evidence statement or deleted. | Example: Original question or topic replaced with unrelated WHOIS date statement. |
| **`INTRODUCED_NEW_INFORMATION`** | Revision introduced new unevidenced facts, boilerplate prose, or leaked prompt reasoning. | Example: Revision appended LLM meta-reasoning (*"We need to produce a revised sentence..."*). |

---

## 5. False-Support Rate Definition

$$\text{False-Support Rate} = \frac{\text{Claims predicted SUPPORTED that Human judges NOT SUPPORTED}}{\text{Total Claims predicted SUPPORTED}}$$

Where "NOT SUPPORTED" includes `PARTIALLY_SUPPORTED`, `CONTRADICTED`, and `UNSUPPORTED` (`NOT_A_CLAIM` entries are excluded from the grounding denominator).
