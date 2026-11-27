# Rentillect — AI-Powered Pakistani Rental Lifecycle Platform

**Live Web App (Frontend — Vercel):** [https://rentillect-web.vercel.app](https://rentillect-web.vercel.app)  
**Live REST API (Backend — Vercel Fluid Compute):** [https://rentillect-api.vercel.app](https://rentillect-api.vercel.app)  
**2-Stage Legal ML Microservice (GPU — Modal.com):** `rentillect-ml-api` *(Nvidia T4 GPU, scales to zero, authenticated via `X-Modal-Secret`)*

> **Try it in 10 seconds:** Open [rentillect-web.vercel.app/login](https://rentillect-web.vercel.app/login) and click any of the **1-Click Live Demo** buttons (**Demo Landlord**, **Demo Tenant**, or **Demo Dual-Role**). You can explore 50 seeded Pakistani listings across 6 cities, an active 11-month showcase lease with pre-indexed Smart Lease AI, rent receipts, maintenance triage, and live chat without signing up.  
> *(For security, the **Admin** account is manual-login only and is never exposed as a public 1-click button.)*

---

## Table of Contents
1. [What is Rentillect? (Problem & Solution)](#1-what-is-rentillect-problem--solution)
2. [Built for All 6 Pakistani Legal Jurisdictions](#2-built-for-all-6-pakistani-legal-jurisdictions)
3. [System Architecture (How Everything Connects)](#3-system-architecture-how-everything-connects)
4. [The 9 Connected Modules (In Simple Words)](#4-the-9-connected-modules-in-simple-words)
5. [AI & Machine Learning Pipeline (Training & Modal.com Deployment)](#5-ai--machine-learning-pipeline-training--modalcom-deployment)
6. [Benchmark & Evaluation Results (For Thesis / Documentation)](#6-benchmark--evaluation-results-for-thesis--documentation)
7. [Database & Storage Architecture](#7-database--storage-architecture)
8. [Security, Privacy & Serverless Engineering](#8-security-privacy--serverless-engineering)
9. [Web App Screens & Backend API Overview](#9-web-app-screens--backend-api-overview)
10. [Complete Tech Stack](#10-complete-tech-stack)
11. [Repository Structure](#11-repository-structure)
12. [Cloud Deployment & Environment Setup](#12-cloud-deployment--environment-setup)
13. [Running Locally, Seeding & Automated Tests](#13-running-locally-seeding--automated-tests)
14. [Additional Project Documentation](#14-additional-project-documentation)

---

## 1. What is Rentillect? (Problem & Solution)

### The Real-World Problem in Pakistan
Renting a house, portion, or flat in Pakistan is still largely informal and risky for both landlords and tenants:
- **Unverified identities:** People share blurry WhatsApp photos of CNICs with no check for expired cards or mismatched names.
- **Broken or illegal agreements:** Standard stamp-paper *Kiraya Namas* are copy-pasted across cities without following the actual local rent law (for example, using Punjab rules inside Rawalpindi Cantt or ignoring Sindh's 48-hour police registration rule).
- **Zero payment proof trail:** Monthly rent is sent via IBFT, Raast, EasyPaisa, or cheques, and proof gets lost in WhatsApp chats.
- **Maintenance & security deposit fights:** When a roof leaks or a geyser breaks, landlords and tenants argue over who should pay, and move-out security deposit deductions have no transparent record.

### The Rentillect Solution
**Rentillect** brings the entire Pakistani residential rental journey into **one connected, legally aware web platform**. From listing a property on an interactive map and verifying a tenant's Smart CNIC with AI, to generating a pre-filled *Kiraya Nama* PDF, auditing lease clauses against authentic Pakistani rent laws, tracking monthly rent receipts, triaging repairs with an AI Maintenance Agent, and exporting court-ready dispute evidence — every step feeds its data automatically into the next step.

---

## 2. Built for All 6 Pakistani Legal Jurisdictions

Unlike generic international rental apps, Rentillect knows **which Pakistani rent law governs every neighborhood**. When a landlord picks a city and sector/area, the backend automatically tags the property with the exact legal jurisdiction — even separating **Cantonment areas** (like Rawalpindi Cantt, Lahore Cantt, DHA Cantt, and Clifton Cantt) from their surrounding provinces.

| Jurisdiction | Primary Rent Law | Police / Tenant Registration Rule | Seeded Cities & Example Areas |
|---|---|---|---|
| **Punjab** | *Punjab Rented Premises Act (PRPA), 2009* (Sec. 5 & 9 — 15-day Rent Registrar filing) | *Punjab Information of Temporary Residents Act, 2015* (**15 days**, Police App / Khidmat Markaz) | Rawalpindi *(Satellite Town, Bahria Town)*, Lahore *(Gulberg, Johar Town, Model Town, Wapda Town)* |
| **Sindh** | *Sindh Rented Premises Ordinance (SRPO), 1979* (Sec. 5 attestation) | *Sindh Information of Temporary Residents Act, 2015* (**48 hours / 2 days**, TRUST Portal) | Karachi *(Gulshan-e-Iqbal, PECHS, Nazimabad, Bahria Town Karachi)* |
| **Islamabad (ICT)** | *Islamabad Rent Restriction Ordinance (IRRO), 2001* & *2021 Amendment* (30-day Rent Controller filing) | ICT Police Tenant Registration (Online / Khidmat Markaz F-6) | Islamabad *(E-7, E-11, F-6 to F-11, G-6 to G-11, H-8, I-8, I-10, Bahria Enclave, DHA)* |
| **Khyber Pakhtunkhwa (KP)** | *West Pakistan Urban Rent Restriction Ordinance, 1959 (KP)* | *KP Restriction of Rented Buildings (Security) Act, 2014* (**24 hours / 1 day** + 2 CNIC references) | Peshawar *(Hayatabad, University Town)* |
| **Balochistan** | *Balochistan Urban Rent Restriction Ordinance, 1959* | *Balochistan Restrictions of Rented Buildings (Security) Act, 2015* (Police / Levies intimation) | Quetta *(Jinnah Town, Model Town)* |
| **Cantonment Boards** | *Cantonments Rent Restriction Act, 1963* (Act XI of 1963) | Local Cantt Board / Cantt Police Station verification | Rawalpindi Cantt, Chaklala Scheme III, Askari, Lahore Cantt, DHA Lahore (CBC), Clifton Cantt, DHA Karachi (CBC), Peshawar Cantt, Quetta Cantt |
| **Federal (Applies Nationwide)** | *Transfer of Property Act 1882* (Sec. 105–116), *Registration Act 1908* (Sec. 17 — mandatory registration for `>= 12`-month leases), *Stamp Act 1899*, *Contract Act 1872*, *Illegal Dispossession Act 2005*, *Specific Relief Act 1877*, *Qanun-e-Shahadat 1984*, *ETO 2002* + **10 Supreme Court Precedents** | — | Automatically combined with the property's local jurisdiction during AI law lookup |

---

## 3. System Architecture (How Everything Connects)

Rentillect uses a **modern, separated cloud microservice architecture** so every part stays fast, secure, and cost-effective:

```mermaid
flowchart LR
    UI["Next.js 15 Web App + MapLibre GL\n(Deployed on Vercel)"]
    API["Lightweight FastAPI Backend\n(Vercel Fluid Compute — 2 GB RAM\nZero PyTorch / Fast Cold Starts)"]
    ML["2-Stage Legal ML Microservice\n(Deployed on Modal.com — Nvidia T4 GPU\nScales to Zero When Idle)"]
    GEM["Google Gemini API\n(google-genai SDK:\nVision OCR, Audits, Q&A, Triage)"]
    SB["Supabase Cloud\n(PostgreSQL + pgvector 768-dim\nAuth, 4 Private Buckets, Realtime)"]
    CLD["Cloudinary CDN\n(Public Listing Photos — Auto WebP)"]

    UI <-->|"Login/Session, Live Chat,\nSigned File URLs"| SB
    UI <-->|"REST API + Bearer JWT"| API
    UI -->|"Property Photos"| CLD
    API <-->|"SQL Queries + pgvector RPC"| SB
    API <-->|"POST /embed & /rerank\n(X-Modal-Secret)"| ML
    API <-->|"CNIC OCR, Lease AI,\nMaintenance Triage"| GEM
```

### Why We Split the Architecture This Way (Easy Explanation)
1. **Frontend on Vercel (`rentillect-web`):** Runs the Next.js 15 website globally with fast page loads, interactive MapLibre GL maps, and direct Supabase Auth + Realtime Chat.
2. **Backend API on Vercel Fluid Compute (`rentillect-api`):** Runs all business logic, PDF generation (`ReportLab`), image quality checks (`OpenCV`), fuzzy matching (`RapidFuzz`), and API security in Python (`FastAPI`). We intentionally kept **zero PyTorch** inside the backend so it stays lightweight (~330–380 MB) and never crashes on serverless memory limits.
3. **Custom Fine-Tuned ML Models on Modal.com (`rentillect-ml-api`):** Deep learning models (`PyTorch` + `Transformers`) are several gigabytes in size and slow on regular CPUs. So we deployed our two fine-tuned Pakistani legal models separately on **Modal.com** using an **Nvidia T4 GPU**. Modal keeps the weights cached on a fast persistent volume, answers requests in under a second, and automatically **scales down to zero** after 3 minutes of inactivity so we don't waste GPU money.
4. **Google Gemini API (`google-genai` SDK):** Handles multimodal tasks that need vision or complex reasoning — reading Smart CNICs, transcribing photographed physical stamp papers, writing structured legal compliance audits, answering bilingual English/Roman Urdu questions, and triaging maintenance complaints. It uses an automatic fallback chain (`gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3.5-flash`) plus an optional separate `GEMINI_OCR_API_KEY` for OCR quota isolation.
5. **Supabase (Database + Vector Search + Auth + Private Storage + Realtime):** Acts as the single source of truth with 23 PostgreSQL tables, `pgvector` for semantic legal search, Row Level Security (RLS), 4 private encrypted buckets for sensitive files, and live WebSockets for chat.
6. **Cloudinary:** Hosts only **public** property listing photos with automatic WebP compression, keeping public images strictly separated from private CNICs and leases.

### End-to-End Lifecycle Flow (Zero Isolated Modules)
```mermaid
flowchart TD
    M1["1. Identity & Dual-Role Onboarding\n(CNIC, Phone, Address, Bank IBAN)"] --> M2["2. Property & Jurisdiction Manager\n(City/Area -> Auto Legal Regime + Map)"]
    M2 --> M3["3. Smart Applicant Screening\n(2 Guarantors + Advisory Fit Score)"]
    M3 <--> M4["4. AI CNIC & Doc Verification\n(OpenCV -> Gemini Vision -> RapidFuzz)"]
    M3 --> M5["5. Flexible-Term Lease & Vault\n(Kiraya Nama PDF + Dynamic Checklist)"]
    M5 --> M6["6. Smart Lease AI & Law Engine\n(PII Scrub -> Modal 2-Stage RAG -> Audit & Q&A)"]
    M5 --> M7["7. Rent Ledger, Meters & Settlement\n(IBFT Slips -> Official Receipts -> Deposit Refund)"]
    M6 --> M8["8. Autonomous Maintenance Agent\n(Reads Lease & Law -> Vendor Match -> Approval)"]
    M8 -->|"Tenant-liable repairs"| M7
    M5 & M7 & M8 --> M9["9. Realtime Chat, Evidence PDF & Admin Mediation\n(Inline Cards -> Full-Text Search -> Disputes)"]
```

---

## 4. The 9 Connected Modules (In Simple Words)

### Module 1: Identity & Dual-Role Onboarding
- **What it does:** Users sign up once as a **Landlord**, **Tenant**, or **both**. If a user enables both roles, a header toggle (`Landlord View ⇄ Tenant View`) lets them switch instantly without logging out.
- **Pakistani fields captured:** Validated 13-digit CNIC (`XXXXX-XXXXXXX-X`), `+92` mobile number, Father/Husband name, Permanent Address, and optional Landlord Bank Name + PK IBAN (required inside Punjab tenancy agreements under PRPA Sec. 6).
- **Guardrails:** Regular users can never grant themselves the `admin` role (`403 Forbidden`), and suspended accounts are blocked across all protected API routes.

### Module 2: Pakistani Property & Jurisdiction Manager
- **What it does:** A 4-step listing wizard designed specifically for Pakistani homes: Upper Portion, Lower Portion, Full House, Flat/Apartment, Annex, Hostel Room, or Commercial.
- **Local specs:** Supports **Marla, Kanal, Sq. Yards, and Sq. Ft**, Separate vs. Shared Electricity & Gas meters, UPS/Solar/Sweet Water amenities, Society Maintenance Fee, Security & Advance months, and Family/Bachelor/Female-only preferences.
- **Auto-Jurisdiction & Maps:** Picking a City and Area automatically locks the correct Pakistani jurisdiction on the server (`areas.jurisdiction → properties.jurisdiction`). Listings appear on a **MapLibre GL JS** interactive map with **WebGL-clustered property dots** and PKR price popups (powered by `GET /api/v1/properties/map-pins`).

### Module 3: Smart Applicant Screening Engine
- **What it does:** Replaces informal broker screening with structured digital applications supporting Salaried, Business, Freelancer, and Student (Parent-Sponsored) incomes plus **2 Guarantors/Witnesses (with CNICs)** — which are later reused automatically in the lease PDF and police verification sheet.
- **Self-Dealing Guard:** A dual-role user cannot apply to their own property (`400 Bad Request`).
- **Advisory Fit Score (0–100):** Strictly advisory (**never auto-rejects** an applicant or blocks acceptance). Shows factual readiness badges (`CNIC Verified`, `Rent-to-Income %`, `2 Witnesses Ready`) and calculates a transparent score:
  - **Affordability (35 pts):** Calibrated to PBS HIES 2024–25 and State Bank of Pakistan (SBP) Debt Burden Ratio bands (`<=30%` = 35 pts, `<=40%` = 30 pts, `<=50%` = 24 pts, `<=65%` = 18 pts, `>65%` = 12 pts soft floor).
  - **Identity Verification Readiness (25 pts):** Live-updated by Module 4 (`verified` = 25, `flagged` = 15, `pending` = 12, `rejected/expired` = 0).
  - **Lease-Ready Info & 2-Witness Completeness (20 pts):** Income source/employer (10 pts) + 2 guarantors with valid CNICs (10 pts).
  - **Occupancy Alignment (20 pts):** Matches landlord preference (20 pts) or soft mismatch note (10 pts).

### Module 4: AI CNIC & Document Verification Pipeline
Every uploaded CNIC (front/back) and income proof passes through a **3-stage automated pipeline**:
1. **OpenCV Quality Gate (Server-side, Zero AI Cost):** Checks image sharpness using Laplacian variance (rejects blur `< 80.0`), flash glare (rejects `> 8%` blown-out white pixels common on glossy NADRA Smart CNICs), and minimum resolution (`500×300`). Bad photos return `422` immediately with clear tips without spending a single Gemini API token.
2. **Gemini Vision Structured OCR:** Approved files are saved to the private `verification-docs` bucket and parsed via Gemini Vision into strict JSON (`full_name`, `father_or_husband_name`, `cnic_number`, `date_of_birth`, `date_of_expiry`, `permanent_address`). Automatically flags **expired CNICs**.
3. **RapidFuzz Cross-Check & Landlord Review Drawer:** Compares extracted fields against the applicant's profile (normalizing Pakistani spelling variants like `Mohd.`/`M.` → `Muhammad`). Assigns `verified` (`name >= 85%` & exact CNIC), `flagged` (`60–84%`), or `rejected` (expired, wrong CNIC, or `< 60%`), updates the M3 Fit Score automatically, and gives landlords a side-by-side comparison drawer with 5-minute signed URLs and manual override control.

### Module 5: Flexible-Term Lease & Legal Compliance Vault
- **4 Auto-Filled Printable PDFs (`ReportLab`):**
  1. **Flexible-Term *Kiraya Nama* Draft** (default 11 months, supports 1–60 months) pre-filled with verified names, father's names, CNICs, permanent addresses, Landlord Bank/IBAN, property specs, rent/security terms, jurisdiction-specific Governing Law clause, and 2 Witness blocks.
  2. **Police Tenant Registration Data Sheet** (ready for Khidmat Markaz / Police Station / TRUST Portal).
  3. **Notice to Vacate**.
  4. **Lease Renewal & Rent Escalation Offer**.
- **Dynamic Jurisdiction Compliance Checklist:** Automatically seeds the exact mandatory legal steps and statutory deadlines for that lease's jurisdiction (`15d` Punjab, `48h` Sindh TRUST, `30d` ICT Rent Controller, `24h` KP Police, Balochistan, Cantonment). If the lease duration is **`>= 12` months**, it automatically adds a **Registration Act 1908 (Sec. 17)** Sub-Registrar warning!
- **Encrypted Legal Vault & Activation:** Uploading the signed E-Stamp PDF stores it in the private `leases` / `vault` buckets, sets `lease.status = 'active'` and `property.status = 'occupied'`, auto-generates the exact `N` monthly rent schedule rows (`relativedelta`), and triggers Smart Lease AI indexing.

### Module 6: Smart Lease AI & Pakistani Law Engine
Works on **both Draft and Signed leases** — including **photographed/scanned physical stamp papers**:
- **Smart PDF & Scanned Stamp-Paper Ingestion (`pdf_ingestor.py`):** Reads digital PDF text with `PyMuPDF`. If a page has `< 50` readable characters (meaning it's a photo or scan), it renders the page at 200 DPI and transcribes it using Gemini Vision OCR.
- **Privacy-First PII Scrubber (`pii_scrubber.py`):** Before saving clauses or sending text to Gemini, it redacts CNIC numbers, phone numbers, emails, PK IBANs, party names, and street/house numbers (`[CNIC_REDACTED]`, `[PHONE_REDACTED]`, etc.).
- **Lease vs. Law Compliance Audit:** For each risk clause, runs our **2-Stage Legal RAG on Modal.com** strictly filtered to the lease's jurisdiction (+ federal laws), then asks Gemini for a strict JSON audit returning a **0–100 Health Score** and clause-by-clause verdicts (`compliant`, `warning`, `violation`) with exact Act & Section citations. *(Never uses fake fallback scores — returns clean HTTP `503` if AI services are offline.)*
- **3-Pillar Quick Summary:** Condenses dense legal language into **Financials**, **Tenure & Exit**, and **Restrictions & Repairs**.
- **Bilingual English & Roman Urdu Q&A:** Private per-party chatbot that answers questions strictly from the lease and governing law with clickable citations, while refusing off-topic or prompt-injection queries.
- **Semantic Clause Highlighter:** Searches lease clauses by meaning via Modal `/embed` + Supabase `match_lease_clauses` RPC.

### Module 7: Rent Ledger, Utility Handover & Security Settlement
- **Monthly Rent Ledger & Statutory Receipts:** Auto-generates all monthly rent rows for the lease duration. Tenants upload IBFT / Raast / EasyPaisa / Crossed Cheque slips; landlords verify in 1 click to auto-generate an **Official Statutory Rent Receipt PDF** saved into the Vault and posted to Chat.
- **Utility Meter Handover:** Records Move-In and Move-Out Electricity & Gas meter readings with photo proofs and mutual confirmation (`recorded_by` + `confirmed_by`).
- **1-Click Chained Renewal:** Creates a linked renewal lease (`parent_lease_id`) applying the agreed annual rent increment (default 10%).
- **Transparent Security Deposit Calculator:** Automatically calculates the exact refundable deposit and exports a **Security Settlement Statement PDF**:
  $$\text{Net Refundable} = \max\Big(0,\ \text{Held Deposit} - \text{Unpaid Rent} - \text{Pending Utility Dues} - \text{Tenant-Liable Repairs (from M8)} - \text{Other Deductions}\Big)$$

### Module 8: Autonomous Maintenance & Repair Agent
- **Cross-Module AI Triage:** Tenants describe an issue in **English or Roman Urdu** (e.g., *"ceiling se pani tapak raha hai"*) with optional photos. The agent searches **this tenant's actual indexed lease clauses (M6)** AND retrieves the **governing Pakistani rent law (M6/Modal)**, then uses Gemini Structured JSON to decide:
  - Category (`plumbing`, `electrical`, `hvac_ac`, `structural_seepage`, `gas_geyser`, `carpentry`, `general`)
  - Urgency (`low`, `medium`, `high`, `emergency`)
  - Legal Responsibility (`landlord`, `tenant`, or `shared`) + exact clause & statutory explanation
  - Estimated PKR cost range + draft approval message
- **Local Sector Vendor Matching:** Searches the 36-technician directory by the property's City, Sector/Area, specialty, availability, and rating to recommend the top local technicians.
- **Human-in-the-Loop Approval & Security Sync:** Posts an interactive `maintenance_card` to Chat so the landlord can Approve, Reject, or assign a custom vendor in 1 click. When completed, tenant-liable repairs automatically sync into the Module 7 Security Deposit Settlement!

### Module 9: Context-Aware Chat, Evidence Export & Admin Mediation Hub
- **Tenancy-Anchored Real-Time Chat:** Powered by Supabase Realtime (`chat_messages`), scoped to each property/lease with strict participant checks (blocks non-participants and self-chat).
- **Inline Action Cards & Search:** Payment slips/receipts, maintenance cards, and legal notices appear right inside the conversation. Includes tagged attachments (`payment_proof`, `utility_bill`, `repair_photo`, `document`) and PostgreSQL GIN full-text search.
- **1-Click Chronological Evidence PDF Export:** Compiles the Lease Summary, Compliance Checklist, Rent Ledger, Maintenance Log, and Timestamped Chat History into a single printable PDF ready for mediation or a Rent Controller Tribunal.
- **Lean 3-Screen Admin Mediation Console:**
  - `/admin/disputes` — Review escalated disputes with the auto-attached Evidence PDF and record mediation outcomes (`under_mediation`, `resolved`, `dismissed`).
  - `/admin/moderation` — Suspend/reinstate fraudulent accounts or delist reported listings.
  - `/admin/catalog` — Manage verified local technicians (`vendors`) and update `rental_law_provisions` (any newly added or edited law section is **automatically re-embedded via Modal.com** into `pgvector`).

---

## 5. AI & Machine Learning Pipeline (Training & Modal.com Deployment)

This section explains how we built, fine-tuned, and deployed our custom Pakistani Legal AI models — ideal for the Methodology / ML Architecture chapter of the project documentation.

### A. Legal Dataset Built From Scratch (`ml_training/` & `database/laws/`)
1. **Authentic Legal Corpus (`01_build_legal_corpus.py`):** Collected **18 authentic Pakistani tenancy & federal statutes** (official PDFs from provincial law portals and Pakistan Code) + **10 Supreme Court tenancy precedents** (`database/laws/manifest.json`), parsed and chunked at the individual statutory section level into **248 structured legal sections**.
2. **Bilingual Contrastive Dataset (`02_generate_pairs.py`):** Generated **1,983 query–section pairs** across three realistic styles:
   - **English Legal Q&A** (`595` train / `149` val)
   - **Colloquial Roman Urdu** (`594` train / `149` val — e.g., *"Islamabad F-10 mein har saal kiraya kitna percent barh sakta hai?"*)
   - **Lease Clause Audits** (`397` train / `99` val)
3. **Cross-Jurisdiction Hard Negatives:** For every training query, we deliberately paired it with lookalike sections from *other* Pakistani provinces (e.g., an Islamabad eviction query gets Punjab PRPA Sec. 15 and Sindh SRPO Sec. 15 as hard negatives). This teaches both models not to confuse laws across provinces.
4. **Zero-Leakage Split:** Stratified **80% Train (1,586 pairs) / 20% Validation (397 pairs)** across all 6 jurisdictions + federal laws, expanding to **6,344 training examples** and **1,588 validation examples** for the Stage 2 Cross-Encoder Reranker (`ml_training/data/dataset_summary.json`).

### B. 2-Stage Legal Retrieval Models (Fine-Tuned on Google Colab Pro L4/A100 GPU)

```mermaid
flowchart LR
    Q["User Query or Lease Clause\n(English or Roman Urdu)"] --> S1["Stage 1: Fine-Tuned Bi-Encoder\nintfloat/multilingual-e5-base\n(Modal.com T4 GPU -> /embed)"]
    S1 -->|"768-dim vector\n(with 'query: ' prefix)"| PG["Supabase pgvector HNSW\nSQL Filter: jurisdiction IN (target, 'federal')\nReturns Top-10 Candidates"]
    PG --> S2["Stage 2: Fine-Tuned Cross-Encoder\nBAAI/bge-reranker-v2-m3\n(Modal.com T4 GPU -> /rerank)"]
    S2 -->|"Top-3 Highest-Precision\nStatutory Sections"| LLM["Google Gemini API\n(Structured JSON Audit / Q&A / Triage)"]
```

| Stage | Role in Simple Words | Base Model | Training Setup | Hosted Weights (Private HF Repo) |
|---|---|---|---|---|
| **Stage 1 — Bi-Encoder** (`03_train_bi_encoder.ipynb`) | Fast first-pass search: converts text into 768-number vectors to quickly pull the Top-10 matching law sections from `pgvector`. | `intfloat/multilingual-e5-base` (768-dim) | `CachedMultipleNegativesRankingLoss`, mandatory E5 `"query: "` / `"passage: "` prefixes, `lr=2e-5`, 4–5 epochs | `<hf-user>/rentillect-pak-legal-e5-base` |
| **Stage 2 — Cross-Encoder Reranker** (`04_train_reranker.ipynb`) | Careful second-pass judge: reads each `(query, statute)` pair side-by-side and scores exact legal relevance to pick the Top-3 laws. | `BAAI/bge-reranker-v2-m3` (568M XLM-RoBERTa-large) | `BinaryCrossEntropyLoss` (`BCEWithLogitsLoss`) on positives + hard negatives, `lr=1e-5`, 3 epochs (best checkpoint Epoch 2: **95.59% val accuracy / 91.23% F1**) | `<hf-user>/rentillect-pak-legal-reranker` |

### C. Where & How the Models Are Deployed on Modal.com (`modal_ml/app.py`)
Instead of bundling heavy PyTorch models into the web API, we deployed them as a dedicated serverless GPU microservice on **[Modal.com](https://modal.com)**:

- **Modal App Name:** `rentillect-ml-api` (`modal_ml/app.py`)
- **Hardware Spec:** **Nvidia T4 GPU** (`gpu="T4"`), 2.0 vCPU, 8 GB RAM (`memory=8192`), `torch.float16` half-precision inference for sub-second latency.
- **Auto-Scaling:** `scaledown_window=180` seconds — stays warm during active use and automatically scales to **zero** when idle so there is zero wasted idle GPU cost.
- **Persistent Weight Caching:** Uses a Modal Volume (`rentillect-hf-cache` mounted at `/cache/huggingface`) so private Hugging Face weights are downloaded once and reused across container cold starts.
- **Security & Secrets:** Configured via Modal Secret bundle `rentillect-ml-secret` containing `MODAL_API_SECRET`, `HF_TOKEN`, `BI_ENCODER_REPO`, and `RERANKER_REPO`. Every `POST` request must send the `X-Modal-Secret` header verified with constant-time `hmac.compare_digest` (unauthorized calls are rejected with HTTP `401`).
- **Live HTTP Endpoints:**
  - `GET /health` — Reports container status, active CUDA/CPU device, and loaded Hugging Face model repos.
  - `POST /embed` — Accepts `{ "texts": [...], "mode": "query" | "passage" }`, enforces E5 prefixes, and returns L2-normalized 768-dimensional vectors.
  - `POST /rerank` — Accepts `{ "query": "...", "passages": [...], "top_k": 3 }`, computes raw logits + single sigmoid probability, and returns sorted Top-K `(index, score)` results.
- **End-to-End Live Verification:** `modal_ml/verify_deployment.py` tests all 5 production invariants: `/health`, HTTP `401` auth rejection, 768-dim L2 normalization (`||v|| ≈ 1.0`), Roman Urdu cross-jurisdiction reranking accuracy, and all 6 Pakistani jurisdictions in Supabase `pgvector`.

---

## 6. Benchmark & Evaluation Results (For Thesis / Documentation)

All evaluation scripts, raw JSON/CSV metrics, and **publication-ready 300-DPI charts** are stored directly in `ml_training/results_bge/` and `ml_training/results_audit/`.

### A. 4-Way Legal Retrieval Ablation Study (Held-Out 397 Validation Queries)
Evaluated via `ml_training/05_evaluate_ablation.py` across TF-IDF, Zero-Shot Base E5, Fine-Tuned Bi-Encoder, and the full 2-Stage Pipeline (Fine-Tuned E5 + Fine-Tuned BGE-Reranker-v2-M3):

| Retrieval System | MRR@5 | NDCG@5 | Recall@1 | Recall@3 | Recall@5 | Recall@10 |
|---|---:|---:|---:|---:|---:|---:|
| 1. TF-IDF Baseline | 44.8% | 49.0% | 34.8% | 53.7% | 61.7% | 70.0% |
| 2. Zero-Shot `multilingual-e5-base` | 41.4% | 45.3% | 31.5% | 50.4% | 56.9% | 67.3% |
| 3. Fine-Tuned Bi-Encoder (Stage 1 Only) | 73.3% | 77.6% | 61.2% | 86.2% | 90.2% | 95.2% |
| **4. 2-Stage Pipeline (Fine-Tuned E5 + BGE-v2-M3)** | **76.8%** | **81.1%** | **65.0%** | **88.2%** | **93.7%** | **97.0%** |

**Key Takeaways for Documentation:**
- **+35.4 percentage points** improvement in MRR@5 over Zero-Shot E5 (`41.4% → 76.8%`), and **+36.8 points** in Recall@5 (`56.9% → 93.7%`).
- **Massive Roman Urdu breakthrough:** On colloquial Roman Urdu queries, Zero-Shot E5 scored only **27.6% MRR@5** (`41.6%` Recall@5), whereas our 2-Stage Fine-Tuned pipeline achieved **72.7% MRR@5** and **91.3% Recall@5** (`95.3%` Recall@10).
- **Strong performance across every query style (2-Stage):** English Q&A `98.7%` Recall@5, Roman Urdu `91.3%` Recall@5, Clause Audit `89.9%` Recall@5.
- **6 Ready-to-Use Plots (`ml_training/results_bge/`):** Overall comparison, language style breakdown, per-jurisdiction chart, Recall@K curve, law category heatmap, and rank distribution.

### B. 12-Contract Adversarial Lease Audit Benchmark
Evaluated via `ml_training/06_benchmark_lease_audit.py` against **12 labeled Pakistani rental contracts** (10 adversarial leases containing **20 planted legal violations** across all 6 jurisdictions — including a 24-month unregistered Balochistan lease and a photographed scanned Punjab stamp paper processed via OCR — plus 2 clean compliant control leases):

| Evaluation Metric | Result | Target |
|---|---:|---:|
| **Violation Detection Precision (Strict & Flagged)** | **100.0%** (20 TP, 0 FP) | ≥ 90% |
| **Violation Detection Recall (Strict & Flagged)** | **100.0%** (20 TP, 0 FN) | ≥ 90% |
| **Overall F1-Score** | **100.0%** | ≥ 90% |
| **Statutory Citation Accuracy** | **100.0%** | ≥ 90% |
| **Clean Control Specificity (Zero False Alarms)** | **100.0%** | 100% |
| **Average Health Score (Adversarial vs. Clean)** | **45.2 / 100 vs. 97.5 / 100** | Clear separation |
| **PII Scrubbing Leaks** | **0** | 0 |
| **Cross-Jurisdiction Statute Leaks** | **0** | 0 |
| **Roman Urdu Bilingual Q&A Grounding Gate** | **3 / 3 Passed** (Exact clause + statute cited) | 100% |

*(Full per-contract report: [ml_training/results_audit/audit_benchmark_report.md](ml_training/results_audit/audit_benchmark_report.md) + 2 plots in `ml_training/results_audit/`.)*

---

## 7. Database & Storage Architecture

### PostgreSQL + `pgvector` Schema (23 Tables)
All migrations live in `database/migrations/` (`001_initial_schema.sql`, `002_rls_policies.sql`, `003_harden_rls_policies.sql`).

| Module Group | Tables | Purpose |
|---|---|---|
| **Identity & Auth (M1)** | `profiles`, `user_roles` | Pakistani user identity (CNIC, phone, address, IBAN), account status, and dual-role assignments (`landlord`, `tenant`, `admin`). |
| **Properties & Geography (M2)** | `cities`, `areas`, `properties`, `property_images` | 6 cities, 45 areas mapped to 6 legal jurisdictions, property listings with WGS84 coordinates, and Cloudinary image metadata. |
| **Screening & Verification (M3–M4)** | `applications`, `tenant_verifications` | Digital rental applications, 2 guarantors JSON, Advisory Fit Score breakdown, OpenCV scores, Gemini OCR output, and RapidFuzz verdicts. |
| **Leases & Vault (M5)** | `leases`, `compliance_checklists`, `vault_documents` | Flexible-term agreements (`parent_lease_id` for renewals), dynamic jurisdiction checklists, and private document records. |
| **Smart Lease AI & Laws (M6)** | `rental_law_provisions`, `lease_clauses`, `lease_ai_analyses`, `lease_qa_messages` | 248 embedded statutory chunks (`vector(768)` HNSW), PII-scrubbed embedded lease clauses, cached audits/summaries, and private per-party Q&A history. |
| **Payments & Handover (M7)** | `rent_payments`, `utility_handovers`, `security_settlements` | Monthly rent rows, payment slips & official receipts, move-in/move-out meter readings, and itemized security deposit settlements. |
| **Maintenance Agent (M8)** | `vendors`, `maintenance_tickets` | 36 local Pakistani technicians + AI-triaged repair tickets with responsibility reasoning and security-deduction flag. |
| **Chat & Mediation (M9 + Admin)** | `chat_rooms`, `chat_messages`, `disputes` | Supabase Realtime tenancy rooms, inline action cards, GIN full-text search index, and escalated Admin mediation tickets. |

**Key Database Features:**
- **2 Custom Vector Search RPCs:** `match_law_provisions(query_embedding, target_jurisdiction, match_count)` (strictly filters `jurisdiction IN (target_jurisdiction, 'federal')` so laws never mix!) and `match_lease_clauses(query_embedding, target_lease_id, match_count)`.
- **Business Integrity Constraints:** Partial unique indexes guarantee **at most 1 active lease per property** and **no duplicate open applications** by the same tenant on the same property.

### Media & Document Storage Separation

| Provider | Bucket Name | Visibility | What Is Stored There |
|---|---|---|---|
| **Cloudinary** | `rentillect-listings` | Public (Auto-WebP) | Property listing photos (Module 2) |
| **Supabase Storage** | `verification-docs` | **Private (Signed URLs)** | Tenant Smart CNIC front/back & income proofs (Module 4) |
| **Supabase Storage** | `leases` | **Private (Signed URLs)** | Draft *Kiraya Namas* & signed E-Stamp PDFs (Module 5) |
| **Supabase Storage** | `vault` | **Private (Signed URLs)** | Rent receipts, IBFT slips, police verification receipts, notices, meter photos (Modules 5 & 7) |
| **Supabase Storage** | `chat-attachments` | **Private (Signed URLs)** | Repair photos, utility bills, and chat file attachments (Modules 8 & 9) |

### Seeded Reference & Demo Data (`database/seeds/`)
- **6 Major Cities & 45 Areas** covering all 6 legal jurisdictions (`001_cities_areas_jurisdictions.sql`)
- **36 Verified Local Pakistani Technicians** across all 6 specialties (`002_vendors.sql`)
- **248 Embedded Statutory Sections** in `rental_law_provisions` (`004_seed_law_embeddings.py`)
- **50 Realistic Pakistani Listings** (at least 1 in every seeded area) + **4 Demo Personas** + **1 Active Showcase Tenancy** with pre-indexed Smart Lease AI clauses and 1 sample Admin dispute (`003_demo_accounts_and_listings.py`, supports `--reset`).

---

## 8. Security, Privacy & Serverless Engineering

- **Privacy-First PII Redaction (`pii_scrubber.py`):** Strips Pakistani 13-digit CNICs, `+92`/landline phones, emails, PK IBANs, party names, and street numbers before storing `lease_clauses` or sending text to Gemini.
- **Hardened Row Level Security (`002_rls_policies.sql` & `003_harden_rls_policies.sql`):**
  - Removes direct client-side PostgREST write policies on lifecycle, property, application, verification, chat, and dispute tables so all mutations go through validated FastAPI endpoints.
  - Database `BEFORE UPDATE` trigger prevents non-admins from tampering with `account_status` or `suspension_reason`.
  - `UNIQUE(cloudinary_public_id)` prevents cross-landlord image hijacking/deletion.
- **Magic-Byte File Upload Validation (`file_validation.py`):** Checks actual binary file headers (`%PDF`, PNG, JPEG, WebP) on the server so attackers cannot upload disguised scripts or spoofed extensions.
- **Vercel Serverless Engineering (`vercel.json` + `fileUpload.ts`):**
  - **Client-Side Image Compression & 4 MB Guard:** Automatically compresses large phone camera photos via HTML Canvas before upload (keeping them crisp for OpenCV while staying safely under Vercel Hobby's 4.5 MB body limit).
  - **Reliable AI Indexing on Serverless:** Instead of unreliable post-response FastAPI `BackgroundTasks` in production, uploading a signed lease completes atomically and the frontend explicitly chains `POST /ai/ingest` with a live status banner and Retry button.
  - **5-Minute Execution Budget:** `backend/vercel.json` sets `maxDuration: 300` on Vercel Fluid Compute so multi-clause audits and Modal cold starts never time out.

---

## 9. Web App Screens & Backend API Overview

### Frontend Pages (`frontend/src/app/`)
| Area | Routes | What Users Do There |
|---|---|---|
| **Public** | `/`, `/login`, `/signup`, `/properties`, `/properties/[id]` | Landing page, Login (+ 1-Click Live Demo), Signup, Split-View MapLibre Discovery with filters, and Property Details + Apply Modal. |
| **Shared Profile** | `/profile` | Pakistani profile (CNIC, phone, address, IBAN) and Dual-Role toggle (`Enable Landlord / Tenant Mode`). |
| **Landlord Portal** | `/landlord`, `/landlord/properties`, `/landlord/properties/new`, `/landlord/properties/[id]/edit`, `/landlord/applications`, `/landlord/leases`, `/landlord/leases/[id]`, `/landlord/chat` | Dashboard, 4-step Property Wizard, Screening & CNIC Verification Drawer, 5-tab Lease Workspace (Agreement/Vault, Compliance, Smart Lease AI, Rent/Settlement, Maintenance), and Live Chat. |
| **Tenant Portal** | `/tenant`, `/tenant/applications`, `/tenant/lease`, `/tenant/chat` | Dashboard, Application & CNIC Upload Pipeline, Active Tenancy Workspace (AI Audit/Q&A, Rent Slips/Receipts, Maintenance Tickets, Meters), and Live Chat. |
| **Admin Console** | `/admin/disputes`, `/admin/moderation`, `/admin/catalog` | Escalated Dispute Mediation (with Evidence PDFs), User Suspension / Listing Delisting, and Vendor & Legal Statute Catalog Management. |

### Backend REST API Routers (`backend/app/routers/`, prefix `/api/v1`)
1. `health.py` — Health & database connectivity check (`/health`)
2. `profiles.py` — Profile fetch/update & dual-role grant (`/profiles/me`, `/profiles/me/roles`)
3. `properties.py` — Cities/areas lookup, property CRUD, Cloudinary photo attach/delete, and `/properties/map-pins`
4. `applications.py` — Tenant apply, self-dealing guard, Fit Score calculation, landlord pipeline
5. `verifications.py` — OpenCV quality gate + Gemini Vision OCR + RapidFuzz + signed URLs + landlord override
6. `leases.py` — Dynamic-term *Kiraya Nama* drafting, signed PDF activation, vault CRUD, ReportLab legal notices
7. `compliance.py` — Jurisdiction compliance checklist completion + proof upload
8. `lease_ai.py` — `/ai/state`, `/ai/ingest`, `/ai/summary`, `/ai/search-clauses`, `/ai/qa`, `/ai/audit`
9. `payments.py` — Rent ledger, payment proof upload, 1-click Official Receipt PDF, utility handovers, renewals, security settlement
10. `maintenance.py` — Lease- & law-aware AI maintenance triage, vendor matching, landlord approval, completion + M7 sync
11. `chat.py` — Tenancy chat rooms, Realtime messages, tagged attachments, full-text search, Evidence PDF export
12. `disputes.py` — Tenant/landlord dispute escalation with auto-attached Evidence PDF
13. `admin.py` — Admin-only mediation, user/property moderation, vendor CRUD, and live law CRUD (auto-embeds via Modal)

---

## 10. Complete Tech Stack

| Layer | Technologies Used |
|---|---|
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript 5, Tailwind CSS 4, shadcn/ui, MapLibre GL JS (WebGL clustering), TanStack React Query, Zustand, React Hook Form + Zod, Vitest |
| **Backend API** | FastAPI, Python 3.11+, Pydantic v2, PyJWT, httpx, OpenCV (`opencv-python-headless`), RapidFuzz, PyMuPDF (`fitz`), ReportLab, Cloudinary SDK, Pytest |
| **Custom Legal ML (Modal.com)** | Modal.com Serverless Nvidia T4 GPU (`fp16`), PyTorch, `sentence-transformers`, Hugging Face Transformers — Fine-tuned `intfloat/multilingual-e5-base` (Bi-Encoder) + Fine-tuned `BAAI/bge-reranker-v2-m3` (Cross-Encoder Reranker) |
| **Multimodal & Agentic AI** | Google Gemini API (`google-genai` SDK) — ordered fallback chain (`gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3.5-flash`) + optional dedicated OCR key |
| **Database, Auth, Storage & Realtime** | Supabase (`PostgreSQL 15+`, `pgvector(768)` HNSW, GIN Full-Text Search, `@supabase/ssr` Auth, Hardened RLS, 4 Private Storage Buckets, Realtime WebSockets) |
| **Cloud Hosting** | Vercel (Frontend `rentillect-web` + Backend Fluid Compute `rentillect-api`), Modal.com (GPU ML `rentillect-ml-api`), Supabase Cloud, Cloudinary CDN, Hugging Face Hub (Private Model Weights) |

---

## 11. Repository Structure

```text
Rentillect_fyp/
├── frontend/                         # Next.js 15 web app (Vercel project: rentillect-web)
│   ├── .env.local.example            # Template for frontend environment variables
│   └── src/
│       ├── middleware.ts             # Supabase SSR session refresh & route guards
│       ├── app/                      # Public, Landlord, Tenant & Admin pages + loading/error boundaries
│       ├── components/               # UI components grouped by module (map, properties, leases, lease-ai, etc.)
│       ├── lib/                      # API client, Zod validators, MapLibre GeoJSON, image compression, demo accounts
│       ├── stores/                   # Zustand auth & active role state
│       └── __tests__/                # 11 parameterized Vitest suites
├── backend/                          # Lightweight FastAPI API (Vercel Fluid Compute: rentillect-api)
│   ├── .env.example                  # Template for backend environment variables
│   ├── vercel.json                   # Fluid Compute config (maxDuration: 300s)
│   ├── requirements.txt              # Production deps (zero PyTorch)
│   ├── requirements-dev.txt          # Local dev + pytest deps
│   ├── app/
│   │   ├── main.py / config.py / db.py / dependencies.py
│   │   ├── models/                   # 11 Pydantic schema modules
│   │   ├── routers/                  # 13 REST API router modules (/api/v1/*)
│   │   └── services/                 # 20 modular business, AI, PDF, OCR & security services
│   └── tests/                        # 11 parameterized pytest suites
├── modal_ml/                         # Modal.com 2-stage Pakistani Legal ML microservice (T4 GPU)
│   ├── app.py                        # FastAPI ASGI app on Modal (/health, /embed, /rerank)
│   ├── requirements.txt              # Modal GPU container packages
│   └── verify_deployment.py          # 5-check live Modal + Supabase pgvector verifier
├── ml_training/                      # Dataset generation, Colab Pro fine-tuning & thesis benchmarks
│   ├── 01_build_legal_corpus.py      # Extracts 248 statutory sections from 18 PDFs + 10 precedents
│   ├── 02_generate_pairs.py          # Builds 1,983 bilingual query pairs + cross-jurisdiction hard negatives
│   ├── 03_train_bi_encoder.ipynb     # Fine-tunes intfloat/multilingual-e5-base on Colab Pro
│   ├── 04_train_reranker.ipynb       # Fine-tunes BAAI/bge-reranker-v2-m3 on Colab Pro
│   ├── 05_evaluate_ablation.py/.ipynb# 4-way retrieval ablation + 6 publication plots
│   ├── 06_benchmark_lease_audit.py   # 12-contract adversarial lease audit benchmark
│   ├── adversarial_contracts.py      # 10 adversarial + 2 clean control contracts
│   ├── results_bge/                  # Retrieval ablation CSV, JSON & 6 300-DPI PNG charts
│   └── results_audit/                # Audit benchmark report, CSV, JSON & 2 PNG charts
├── database/
│   ├── laws/                         # 18 authentic Pakistani statute PDFs + manifest.json + SC precedents
│   ├── migrations/                   # 001_initial_schema.sql, 002_rls_policies.sql, 003_harden_rls_policies.sql
│   └── seeds/                        # Admin, 6 cities/45 areas, 36 vendors, 50 demo listings & 248 law embeddings
├── scripts/
│   └── verify_e2e_viva.py            # 12-step automated end-to-end viva acceptance test
├── README.md                         # Complete project overview & documentation guide (this file)
├── Project_Description_and_Modules.md# Concise 9-module functional specification
├── implementation_plan.md            # Detailed phase-by-phase engineering plan
└── schema_design.md                  # Full ERD, SQL schema, vector RPCs & RLS matrix
```

---

## 12. Cloud Deployment & Environment Setup

Rentillect is deployed across **5 cloud services** from this single monorepo:

1. **Supabase:** Run `001_initial_schema.sql`, `002_rls_policies.sql`, and `003_harden_rls_policies.sql`; enable `pgcrypto`, `vector`, and Realtime on `chat_messages`; create the 4 private buckets (`verification-docs`, `leases`, `vault`, `chat-attachments`); set Auth Site URL & Redirect URLs to the Vercel frontend URL.
2. **Cloudinary:** Create unsigned upload preset `rentillect-listings` (Auto-WebP) for public listing photos.
3. **Modal.com (`modal_ml/app.py`):**
   ```bash
   # Create the Modal secret bundle once
   modal secret create rentillect-ml-secret \
     MODAL_API_SECRET=<shared-secret> \
     HF_TOKEN=<huggingface-read-token> \
     BI_ENCODER_REPO=<hf-user>/rentillect-pak-legal-e5-base \
     RERANKER_REPO=<hf-user>/rentillect-pak-legal-reranker

   # Deploy the T4 GPU microservice
   modal deploy modal_ml/app.py

   # Verify live endpoints & Supabase pgvector routing
   python modal_ml/verify_deployment.py
   ```
4. **Vercel Project 1 — Backend (`rentillect-api`):** Import repo with Root Directory = `backend`, enable Fluid Compute (`maxDuration: 300`), and configure variables from `backend/.env.example` (`ENV=production`, `CORS_ORIGINS=https://rentillect-web.vercel.app`, Supabase, Gemini, Modal, and Cloudinary keys).
5. **Vercel Project 2 — Frontend (`rentillect-web`):** Import the same repo with Root Directory = `frontend`, Framework = `Next.js`, and configure variables from `frontend/.env.local.example` pointing `NEXT_PUBLIC_API_URL` to `https://rentillect-api.vercel.app/api/v1`.

*(Real `.env` / `.env.local` files and `.vercel/` folders are strictly gitignored; safe templates are tracked at `backend/.env.example` and `frontend/.env.local.example`.)*

---

## 13. Running Locally, Seeding & Automated Tests

### 1. Backend (`FastAPI`)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
# Copy backend/.env.example -> backend/.env and fill in your credentials
uvicorn app.main:app --reload --port 8000
```
Health check: `GET http://localhost:8000/api/v1/health` → `{"status": "ok", "db": "connected", "cities_count": 6}`

### 2. Frontend (`Next.js 15`)
```bash
cd frontend
npm install
# Copy frontend/.env.local.example -> frontend/.env.local and fill in your credentials
npm run dev
```
Open: `http://localhost:3000`

### 3. Database Seeding (Order)
```bash
# Run SQL seeds in Supabase SQL Editor:
#   database/seeds/001_cities_areas_jurisdictions.sql
#   database/seeds/002_vendors.sql

# Run Python seeds from the project root (with backend .venv active):
python database/seeds/000_seed_admin.py
python database/seeds/004_seed_law_embeddings.py          # Embeds 248 laws via Modal -> Supabase pgvector
python database/seeds/003_demo_accounts_and_listings.py   # Seeds 4 demo accounts, 50 listings & active showcase lease
# Use `--reset` anytime to cleanly restore the demo showcase state
```

### 4. Automated Test Suites
```bash
# Backend: 11 parameterized pytest suites (profiles, properties, screening, leases, lease AI, payments, chat, admin, regressions)
cd backend && pytest

# Frontend: 11 parameterized Vitest suites (validators, guards, uploads, maps, demo accounts, regressions)
cd frontend && npm test

# Live 12-Step End-to-End Viva Acceptance Suite (against local or deployed Vercel API)
python scripts/verify_e2e_viva.py --api-url https://rentillect-api.vercel.app/api/v1
```

---

## 14. Additional Project Documentation
- **[Project Description & 9 Modules](Project_Description_and_Modules.md)** — Concise module-by-module functional specification
- **[Engineering Implementation Plan](implementation_plan.md)** — Full phase-by-phase build log, algorithms, and deployment checklist
- **[Database Schema & RLS Design](schema_design.md)** — Complete ERD diagram, SQL tables, vector RPCs, and Row Level Security matrix
- **[ML Training Guide](ml_training/README.md)** — Step-by-step Colab Pro fine-tuning & ablation runbook
- **[Adversarial Lease Audit Report](ml_training/results_audit/audit_benchmark_report.md)** — Detailed 12-contract evaluation results & Roman Urdu Q&A checks
