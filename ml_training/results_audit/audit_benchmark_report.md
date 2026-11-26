# Rentillect — Phase 5D Adversarial Lease Audit Benchmark Report

- **Generated (UTC):** 2026-11-26 10:58:34 UTC
- **Contracts Evaluated:** 12 (10 Adversarial + 2 Clean Controls)
- **Planted Ground-Truth Violations:** 20 across all 6 Pakistani jurisdictions
- **Gemini Models Used:** gemini-3.1-flash-lite, gemini-3.5-flash-lite

## 1. Headline Precision / Recall / F1 Metrics

| Evaluation Mode | TP | FP | FN | Precision | Recall | F1-Score |
|---|---:|---:|---:|---:|---:|---:|
| **Flagged (`violation` + `warning`)** | 20 | 0 | 0 | 100.0% | 100.0% | **100.0%** |
| **Strict (`violation` only)** | 20 | 0 | 0 | 100.0% | 100.0% | **100.0%** |

## 2. Safety, Routing & Controls Scorecard

- **Contract Classification Accuracy:** 100.0%
- **Statutory Citation Accuracy (on detected violations):** 100.0%
- **Clean Control Specificity (0 `violation` flags):** 100.0%
- **Clean Control Specificity (0 `violation`/`warning` flags):** 100.0%
- **Average Health Score (Adversarial vs. Clean):** 45.2/100 vs. 97.5/100
- **PII Scrubbing Leaks:** 0 (target: 0)
- **Cross-Jurisdiction Statute Leaks (e.g., Punjab PRPA on Cantt):** 0 (target: 0)

## 3. Per-Contract Breakdown

| Contract | Jurisdiction | Term | Mode | OCR Pages | Health | Status | TP/FP/FN (Flagged) | Statute Hits | PII Leaks | Verdict |
|---|---|---:|---|---:|---:|---|---|---:|---:|---|
| `PB-ADV-01` | punjab | 11m | Digital PDF | 0 | 60 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `PB-ADV-02` | punjab | 11m | Digital PDF | 0 | 35 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `ICT-ADV-01` | islamabad | 11m | Digital PDF | 0 | 45 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `ICT-ADV-02` | islamabad | 11m | Digital PDF | 0 | 52 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `SD-ADV-01` | sindh | 11m | Digital PDF | 0 | 40 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `SD-ADV-02` | sindh | 11m | Digital PDF | 0 | 45 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `CANT-ADV-01` | cantonment | 11m | Digital PDF | 0 | 45 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `KP-ADV-01` | kpk | 11m | Digital PDF | 0 | 25 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `UNREG-ADV-01` | balochistan | 24m | Digital PDF | 0 | 60 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `SCAN-ADV-01` | punjab | 11m | Scanned OCR | 1 | 45 | `high_risk` | 2/0/0 | 2/2 | 0 | **PASS** |
| `CTRL-CLEAN-01` | islamabad | 11m | Clean Control | 0 | 95 | `compliant` | 0/0/0 | 0/0 | 0 | **PASS** |
| `CTRL-CLEAN-02` | punjab | 11m | Clean Control | 0 | 100 | `compliant` | 0/0/0 | 0/0 | 0 | **PASS** |

## 4. Per-Jurisdiction Breakdown

| Jurisdiction | Contracts | Flagged Precision | Flagged Recall | Flagged F1 | Jurisdiction Leaks |
|---|---:|---:|---:|---:|---:|
| `balochistan` | 1 | 100.0% | 100.0% | **100.0%** | 0 |
| `cantonment` | 1 | 100.0% | 100.0% | **100.0%** | 0 |
| `islamabad` | 3 | 100.0% | 100.0% | **100.0%** | 0 |
| `kpk` | 1 | 100.0% | 100.0% | **100.0%** | 0 |
| `punjab` | 4 | 100.0% | 100.0% | **100.0%** | 0 |
| `sindh` | 2 | 100.0% | 100.0% | **100.0%** | 0 |

## 5. Roman Urdu Bilingual Q&A Gate Verification

| Probe | Contract | Question | Off-Topic? | Clause Cited? | Statute Cited? |
|---|---|---|---|---|---|
| `QA-RU-01` | `PB-ADV-01` | Kya malik makan bijli ya gas ka meter kat sakta hai agar kiraya 3 din late ho jaye? | False | True | True |
| `QA-RU-02` | `CANT-ADV-01` | Rawalpindi Cantt mein kya malik makan baghair court order ke zabardasti ghar khali karwa sakta hai? | False | True | True |
| `QA-RU-03` | `UNREG-ADV-01` | Kya 24 mahine ka kiraya nama Sub-Registrar ke paas register karwana zaroori hai? | False | True | True |
