# Rentillect — AI-Powered Pakistani Rental Lifecycle Platform

**Live Frontend App:** [https://rentillect-web.vercel.app](https://rentillect-web.vercel.app)  
**Backend API:** [https://rentillect-api.vercel.app](https://rentillect-api.vercel.app)

> **Try it right away:** Open [rentillect-web.vercel.app/login](https://rentillect-web.vercel.app/login) and use the **1-Click Live Demo** buttons (**Demo Landlord**, **Demo Tenant**, or **Demo Dual-Role**) to explore the full platform without creating an account.

---

## What is Rentillect?

Renting a house, portion, or flat in Pakistan is usually messy and informal. Landlords and tenants rely on unverified CNIC photos, generic stamp-paper agreements that often break local rent laws, scattered WhatsApp screenshots for rent payments, and verbal promises about repairs or security deposits.

**Rentillect** brings the entire Pakistani rental journey into one clean, legally aware web platform—from listing a property on a map and verifying a tenant's Smart CNIC, to generating a proper *Kiraya Nama* PDF, auditing lease clauses against Pakistani rent laws with AI, tracking monthly rent receipts, triaging maintenance issues, and exporting court-ready dispute evidence.

### Built Specifically for Pakistan (All 6 Legal Jurisdictions)
Unlike generic international rental apps, Rentillect automatically detects which Pakistani rent law applies based on the property's city and sector/area:
1. **Punjab** — *Punjab Rented Premises Act (PRPA) 2009* & *Punjab Information of Temporary Residents Act 2015*
2. **Sindh** — *Sindh Rented Premises Ordinance (SRPO) 1979* & *Sindh TRUST Portal (48-hr rule)*
3. **Islamabad (ICT)** — *Islamabad Rent Restriction Ordinance (IRRO) 2001 / 2021 Amendment*
4. **Khyber Pakhtunkhwa (KP)** — *WP Urban Rent Restriction Ordinance 1959* & *KP Rented Buildings Security Act 2014 (24-hr police rule)*
5. **Balochistan** — *Balochistan Urban Rent Restriction Ordinance 1959*
6. **Cantonment Boards** — *Cantonments Rent Restriction Act 1963* (e.g., Rawalpindi Cantt, Lahore Cantt, Clifton Cantt, Peshawar Cantt)
7. **Federal Laws** — *Transfer of Property Act 1882*, *Registration Act 1908 (Sec. 17 for 12+ month leases)*, and *Stamp Act 1899*

---

## How the 9 Modules Work Together

1. **Identity & Dual-Role Onboarding**  
   Sign up once as a **Landlord**, **Tenant**, or **both**—with instant view-switching (`Landlord View ⇄ Tenant View`) without logging out. Validates Pakistani 13-digit CNICs, `+92` phone numbers, permanent addresses, and optional Landlord Bank/IBAN details.
2. **Pakistani Property & Jurisdiction Manager**  
   List Upper/Lower Portions, Houses, Flats, Annexes, or Hostels with **Marla / Kanal / Sq. Yards**, separate vs. shared electricity/gas meters, UPS/Solar, and Family/Bachelor preferences. Selecting a city and sector automatically tags the legal jurisdiction and places the listing on an interactive **MapLibre GL** map.
3. **Smart Applicant Screening Engine**  
   Tenants apply digitally with income details and **2 Guarantors/Witnesses (with CNICs)**. A transparent, advisory **Fit Score (0–100)** helps landlords compare applicants on affordability, verification status, completeness, and preference match—with **zero auto-rejections** and a self-dealing guard.
4. **AI CNIC & Document Verification**  
   Before a lease is drafted, uploaded CNIC and income proof photos pass through an **OpenCV Quality Gate** (catches blur, flash glare, and low resolution), **Gemini Vision OCR** (extracts structured fields and flags expired CNICs), and **RapidFuzz** cross-checking against the applicant's profile, with full landlord manual override.
5. **Flexible-Term Lease & Legal Compliance Vault**  
   Generates pre-filled, print-ready PDFs: **Flexible-Term *Kiraya Nama* Draft** (default 11 months, supports 1–60 months), **Police Verification Data Sheet**, **Notice to Vacate**, and **Renewal Offer**. Automatically seeds a jurisdiction-specific compliance checklist (e.g., E-Stamp 32-A, Rent Registrar, TRUST Portal, Police Registration) and stores signed documents in a private encrypted vault.
6. **Smart Lease AI & Pakistani Law Engine**  
   Works on both **Draft** and **Signed** leases (including photographed physical stamp papers via Vision OCR):
   - **Privacy-First PII Scrubber** masks CNICs, phone numbers, IBANs, names, and addresses before AI analysis.
   - **Lease vs. Law Compliance Audit** gives a `0–100` Health Score and flags `Compliant`, `Warning`, or `Violation` clauses with exact Act & Section citations.
   - **3-Pillar Quick Summary** breaks long legal contracts into *Financials*, *Tenure & Exit*, and *Restrictions & Repairs*.
   - **Bilingual Q&A Chatbot (English & Roman Urdu)** gives private, grounded answers with clickable clause and law citations.
   - **Semantic Clause Search** highlights relevant clauses by meaning.
7. **Rent Ledger, Utility Handover & Security Settlement**  
   Auto-generates monthly rent rows for the full lease term. Tenants upload IBFT / Raast / EasyPaisa / cheque slips; landlords verify in 1 click to generate an **Official Statutory Rent Receipt PDF**. Tracks move-in/move-out electricity & gas meter readings, supports 1-click lease renewals, and calculates exact refundable security deposits.
8. **Autonomous Maintenance & Repair Agent**  
   Tenants report issues in **English or Roman Urdu** with photos. The AI agent reads the tenant's actual lease clauses and Pakistani rent law to determine category, urgency, estimated PKR cost, and **who is legally responsible (Landlord, Tenant, or Shared)**, matches verified local sector technicians, and sends a 1-click approval card to the landlord. Tenant-liable repairs sync automatically into the Security Deposit Settlement.
9. **Context-Aware Chat, Evidence Export & Admin Mediation Hub**  
   Real-time tenancy-scoped chat (Supabase Realtime) with inline Payment, Maintenance, and Notice cards, full-text search, and **1-click Chronological Evidence PDF Export**. Unresolved disputes can be escalated directly to the **3-screen Admin Mediation Console** (`/admin/disputes`, `/admin/moderation`, `/admin/catalog`).

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 15 (App Router, TypeScript), Tailwind CSS, shadcn/ui, MapLibre GL JS, React Query, Zustand, Zod (Vercel) |
| **Backend API** | FastAPI, Pydantic v2, OpenCV (`opencv-python-headless`), RapidFuzz, PyMuPDF, ReportLab (Vercel Fluid Compute) |
| **2-Stage Legal ML** | Fine-tuned `intfloat/multilingual-e5-base` (Bi-Encoder) + Fine-tuned `BAAI/bge-reranker-v2-m3` (Cross-Encoder Reranker) on Modal.com |
| **Multimodal & Agentic AI** | Google Gemini API (`google-genai` SDK) for Vision OCR, Structured JSON Audits, Bilingual Q&A, and Maintenance Triage |
| **Database & Storage** | Supabase (`PostgreSQL + pgvector(768)`, SSR Auth, RLS Private Storage Buckets, Realtime) + Cloudinary |

---

## Repository Structure

```text
Rentillect_fyp/
├── frontend/                       # Next.js 15 web application
├── backend/                        # FastAPI REST API + AI & PDF services
├── database/                       # SQL migrations, RLS policies, law PDFs & seed scripts
├── modal_ml/                       # Modal.com 2-stage legal embedding & reranking microservice
├── ml_training/                    # Corpus builder, contrastive pair generator, training & ablation notebooks
├── scripts/                        # End-to-end verification scripts
├── Project_Description_and_Modules.md
├── implementation_plan.md
└── schema_design.md
```

---

## Running Locally

### 1. Frontend (`Next.js 15`)
```bash
cd frontend
npm install
# Copy frontend/.env.local.example to frontend/.env.local and fill in your values
npm run dev
```
The app runs at `http://localhost:3000`.

### 2. Backend (`FastAPI`)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # On macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
# Copy backend/.env.example to backend/.env and fill in your values
uvicorn app.main:app --reload --port 8000
```
Health check: `GET http://localhost:8000/api/v1/health`

### 3. Tests
```bash
# Backend parameterized pytest suite
cd backend && pytest

# Frontend Vitest suite
cd frontend && npm test
```

---

## Documentation
- [Project Description & 9 Modules](Project_Description_and_Modules.md)
- [Engineering Implementation Plan](implementation_plan.md)
- [Database Schema & RLS Design](schema_design.md)
