# Rentillect — Project Description & Modules

## Project Description

**Rentillect** is an AI-powered, legally aware rental lifecycle management platform built specifically for the Pakistani residential rental market. Traditional renting in Pakistan relies on informal brokers, unverified identity documents, generic stamp-paper agreements that violate provincial rent laws, scattered WhatsApp payment proofs, and unresolved maintenance or security deposit disputes.

Rentillect digitizes and connects the entire tenancy lifecycle—from property discovery and CNIC verification to jurisdiction-specific lease generation, AI legal auditing, rent ledgers, autonomous maintenance triage, and dispute mediation—under one unified platform. It models **all 6 Pakistani legal jurisdictions** (Punjab, Sindh, Islamabad/ICT, Khyber Pakhtunkhwa, Balochistan, and Cantonment Boards) alongside federal laws (Transfer of Property Act 1882, Registration Act 1908, Stamp Act 1899), ensuring every listing, compliance checklist, legal audit, and repair liability decision reflects the exact statute governing that property's location.

### Core Technical Architecture
- **Frontend:** Next.js 15 (App Router, TypeScript, Tailwind CSS, shadcn/ui) + MapLibre GL JS (deployed on Vercel)
- **Backend API:** Lightweight FastAPI (Python, deployed on Vercel Fluid Compute)
- **2-Stage Legal ML Microservice:** Fine-tuned `intfloat/multilingual-e5-base` Bi-Encoder + fine-tuned `BAAI/bge-reranker-v2-m3` Cross-Encoder Reranker hosted on Modal.com
- **Multimodal & Agentic AI:** Google Gemini API (`google-genai` SDK) for Vision OCR, Structured JSON Legal Audits, Bilingual English/Roman Urdu Q&A, and Autonomous Maintenance Triage
- **Database, Auth, Storage & Realtime:** Supabase (`PostgreSQL + pgvector(768)`, SSR Auth, RLS-protected Private Storage Buckets, and Realtime) + Cloudinary for public listing media

---

## Planned Modules & Functional Elements (FEs)

### Module 1: Identity & Dual-Role Onboarding

Establishes verified Pakistani user identity, role-based access, and payout details once, reused everywhere.

- **FE 1 — Supabase Dual-Role Auth & Role-Adaptive Shell:** Direct Next.js `@supabase/ssr` authentication supporting Landlord and Tenant roles (with instant `Landlord View ⇄ Tenant View` switching if a user holds both, while strictly blocking `admin` self-grant).
- **FE 2 — Pakistani Profile & Banking Details:** Captures validated 13-digit CNIC (`XXXXX-XXXXXXX-X`), `+92` phone, father/husband name, permanent address, and optional Landlord Bank/IBAN (legally required inside Punjab tenancy agreements under PRPA Sec. 6).
- **FE 3 — Lifecycle-Adaptive Dashboard & Guardrails:** Role-based dashboard that surfaces live next actions (pending verifications, rent due, maintenance approvals) with middleware route guards and suspended-account enforcement.
- **Feeds into:** M2 (Owner), M3 (Applicant), M4 (CNIC Cross-Check), M5 (Auto-filled Lease Parties & Bank Details).

---

### Module 2: Pakistani Property & Jurisdiction Manager

Models how Pakistani properties are actually listed, filtered, and legally governed.

- **FE 1 — Pakistani Listing Builder:** 4-step Zod-validated wizard capturing Upper/Lower Portion, Full House, Flat, Annex, Hostel; size in Marla / Kanal / Sq. Yards; separate vs. shared Electricity & Gas meters, UPS/Solar, society maintenance fee, security/advance months, Family vs. Bachelor preference, and Cloudinary WebP photo gallery.
- **FE 2 — Automatic Area-to-Jurisdiction Tagging:** Cascading City → Sector/Society selector that automatically binds the property server-side to one of 6 Pakistani legal regimes (Punjab, Sindh, Islamabad/ICT, KP, Balochistan, or Cantonment).
- **FE 3 — Interactive MapLibre GL & Filtered Discovery:** Draggable map pin-drop + public browsing with clustered PKR price markers and real Pakistani filters (city, sector, PKR rent range, portion/house type, occupancy preference, separate meter, furnished).
- **Feeds into:** M3 (Preference & Rent Rules), M5 (Compliance Checklist), M6 (Strict Law RAG Filter), M8 (Sector for Local Vendors).

---

### Module 3: Smart Applicant Screening Engine

Replaces informal broker screening with structured, non-gatekeeping Pakistani tenant evaluation.

- **FE 1 — Pakistani Digital Application & Self-Dealing Guard:** Supports Salaried, Business, Freelancer, and Student (Parent-Sponsored) income types, occupancy type & household size, intended lease duration, and 2 Guarantors/References with 13-digit CNICs (blocks dual-role users from applying to their own property).
- **FE 2 — Advisory Pakistani Fit Score (0–100):** Low-potency, zero-auto-reject weighted breakdown: Affordability calibrated to PBS HIES & SBP DBR (35%) + Identity Verification Readiness from M4 (25%) + Lease-Ready Info & 2-Witness Completeness (20%) + Occupancy Alignment from M2 (20%).
- **FE 3 — Screening Pipeline & 1-Click Lease Handoff:** Visual status tracker (`Submitted → Verifying Docs → Shortlisted → Accepted / Rejected`); accepting an applicant automatically closes competing open applications and opens M5 Lease Drafting.
- **Connects to:** Triggers M4 on submit; receives live Verified Badge/Score updates from M4; hands off accepted tenant to M5.

---

### Module 4: AI CNIC & Document Verification Pipeline

Automates Pakistani ID and income validation before a lease is ever drafted.

- **FE 1 — OpenCV Quality Gate:** Instant server-side blur (Laplacian variance `< 80.0`), flash glare (`> 8%` blown-out pixels on glossy NADRA Smart CNICs), and resolution (`< 500×300`) detection, returning `422` guidance before spending any AI tokens.
- **FE 2 — Gemini Vision Structured Extraction:** Stores approved uploads in private Supabase Storage (`verification-docs`) and runs Gemini Vision with strict Pydantic schemas to extract Full Name, Father/Husband Name, CNIC, DOB, Expiry Date (auto-flags expired CNICs), and Permanent Address from CNIC front/back + income proof.
- **FE 3 — Fuzzy Cross-Check & Landlord Review Drawer:** Uses `rapidfuzz` against M1/M3 data (normalizing Pakistani variants like `Mohd.`/`M.` → `Muhammad`) to output `Verified` / `Flagged` / `Rejected` with side-by-side field-level mismatch highlights, 5-minute signed URLs, and manual landlord override.
- **Feeds into:** Live-updates M3 Fit Score & status; auto-populates verified CNIC, father's name, and permanent address into M5.

---

### Module 5: Flexible-Term Lease & Legal Compliance Vault

Turns an accepted, verified applicant into a legally compliant Pakistani tenancy.

- **FE 1 — Auto-Filled Pakistani Legal PDF Generator:** Uses `ReportLab` + M1–M4 data to generate print-ready PDFs: Flexible-Term *Kiraya Nama* Draft (default 11 months, supports 1–60 months with jurisdiction-specific clauses & 2 witness blocks), Police Verification Data Sheet, Notice to Vacate, and Lease Renewal & Escalation Offer.
- **FE 2 — Dynamic Jurisdiction Compliance Checklist:** Adapts automatically to M2's legal regime across all 6 jurisdictions (Punjab: E-Stamp 32-A, PRPA Sec. 5/9 [15d], Police App [15d]; Sindh: SRPO Attestation, TRUST Portal [48 hrs]; ICT: Rent Controller [30d], Khidmat Markaz; KP: 2 References, Police [24 hrs]; Balochistan & Cantonment) — plus an automatic Registration Act 1908 Sec. 17 warning for `>= 12`-month leases.
- **FE 3 — Encrypted Legal Vault & Activation:** Private Supabase Storage (RLS + short-lived signed URLs) holding signed E-Stamp PDFs, compliance proofs, and notices; uploading the signed lease marks the property `occupied` and auto-generates exact `N`-month rent rows.
- **Feeds into:** Draft and signed PDFs power M6 (Smart Lease AI Indexing & Audit), activate M7 (Rent Ledger), and auto-create the M9 Chat Room.

---

### Module 6: Smart Lease AI & Pakistani Law Engine

Core NLP/RAG differentiator—privacy-safe, bilingual, and jurisdiction-accurate across both Draft and Signed leases.

- **FE 1 — Privacy-First Ingestion & Semantic Clause Highlighter:** `PyMuPDF` (+ Gemini Vision OCR for photographed/scanned stamp-paper PDFs) extracts text → `pii_scrubber` redacts CNICs/phones/IBANs/names/addresses → Modal Bi-Encoder (`multilingual-e5-base`) embeds clauses into `pgvector` for semantic clause search and highlighting.
- **FE 2 — Bilingual Q&A & 3-Pillar Rule Brief:** Private per-party English + Roman Urdu Q&A strictly grounded in the lease and governing statutes with clickable clause/law citations and off-topic refusal, plus a structured 3-Pillar Brief (Financials, Tenure & Exit, Restrictions & Repairs).
- **FE 3 — Two-Stage Jurisdiction-Filtered "Lease vs. Law" Auditor:** SQL pre-filters `pgvector` by M2's jurisdiction → Modal Fine-Tuned Bi-Encoder retrieves Top-10 statutory sections → Modal Fine-Tuned Cross-Encoder Reranker (`bge-reranker-v2-m3`) picks Top-3 → Gemini Structured JSON outputs a `0–100` Health Score and flags `compliant` / `warning` / `violation` with exact Act & Section citations (zero fake fallbacks).
- **Feeds into:** Its indexed lease clauses and statutory maintenance duties are queried live by M8 (Autonomous Maintenance Agent).

---

### Module 7: Rent Ledger, Utility Handover & Security Settlement

Manages the day-to-day financial lifecycle of an active Pakistani tenancy.

- **FE 1 — Move-In / Move-Out Meter & Deposit Handover:** Records starting/ending Electricity & Gas meter readings with photo proof and mutual confirmation, alongside Security Deposit, Advance Rent, and annual increment % (default 10%).
- **FE 2 — Pakistani Rent Ledger & Statutory Rent Receipts:** Auto-generates monthly rent rows matching the lease term. Tenant uploads IBFT / Raast / EasyPaisa / Crossed Cheque slip; Landlord verifies with 1 click → auto-generates a downloadable Official Statutory Rent Receipt PDF into the Vault and Chat.
- **FE 3 — Chained Renewal & Security Settlement Calculator:** 1-click chained lease renewal (`parent_lease_id`, applying agreed annual increment) OR itemized Move-Out Calculator (`MAX(0, Held Deposit − Unpaid Rent − Utility Dues − Tenant-Liable Repairs from M8 − Other Deductions)`) with downloadable Settlement Statement PDF.
- **Connects to:** Activated by M5; pulls completed tenant-liable repair costs from M8; posts payment slip/receipt cards into M9; allows escalating settlement disputes to Admin Mediation.

---

### Module 8: Autonomous Maintenance & Repair Agent

Cross-module Agentic AI—grounding repair liability in the actual lease and Pakistani law.

- **FE 1 — Lease- & Law-Aware Issue Triage (Structured JSON):** Tenant submits a complaint in English or Roman Urdu (+ optional photos). The agent queries M6's lease clauses and 2-stage Pakistani law retriever, then runs Gemini Structured Output to determine `category`, `urgency`, `responsibility` (Landlord / Tenant / Shared + legal reasoning), estimated PKR cost range, and an approval draft.
- **FE 2 — Sector-Aware Vendor Matching:** Matches a verified registry of local Pakistani technicians filtered by M2's City & Sector/Area + specialty + availability + rating, returning top-ranked options.
- **FE 3 — Human-in-the-Loop Landlord Approval & M7 Sync:** Posts an interactive `maintenance_card` (triage reasoning, clause/law citations, photo, matched vendor, estimated PKR) for 1-click Approve / Reject / Assign Custom Vendor; on completion, logs actual cost and automatically syncs tenant-liable repairs into M7 Security Settlement.
- **Connects to:** Reads lease rules & statutes from M6 and sector from M2; posts interactive approval/status cards to M9; syncs tenant-liable repair costs to M7.

---

### Module 9: Context-Aware Chat, Evidence Export & Admin Mediation Hub

Replaces scattered WhatsApp threads with a tenancy-scoped, legally exportable audit trail.

- **FE 1 — Tenancy-Anchored Real-Time Chat:** Supabase Realtime rooms bound directly to a specific Property / Active Lease (blocks self-chat and non-participants).
- **FE 2 — Inline Action Cards & Categorized Attachments:** Payment Slips/Receipts (M7), Maintenance Approvals (M8), and Legal Notices (M5) render inline as clickable system cards alongside tagged private attachments (`payment_proof`, `utility_bill`, `repair_photo`, `document`).
- **FE 3 — Full-Text Search, Evidence PDF Export & Dispute Escalation:** PostgreSQL GIN full-text search across chat history + 1-click Chronological Tenancy & Dispute Evidence PDF export (Lease summary, Compliance checklist, Rent ledger, Maintenance log, Timestamped Chat), with direct escalation to the Lean 3-Screen Admin Mediation Console (`/admin/disputes`, `/admin/moderation`, `/admin/catalog`).
- **Connects to:** Unified communication, audit, and dispute-resolution layer across M3, M5, M7, and M8.
