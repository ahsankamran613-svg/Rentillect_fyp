# Rentillect — Complete Engineering Implementation Plan

> **Workspace:** `d:\Rentillect_fyp` (Clean Rebuild — Completed & Deployed)  
> **Scope:** 9 Interconnected Pakistani Rental Lifecycle Modules + Lean Admin Mediation Console  
> **Stack:** Next.js 15 + MapLibre GL JS (Vercel — `https://rentillect-web.vercel.app`) • Lightweight FastAPI (Vercel Fluid Compute — `https://rentillect-api.vercel.app`, Zero PyTorch) • 2-Stage Legal ML Service (Modal.com T4 GPU) • Supabase (`PostgreSQL + pgvector(768) + Auth + Private Storage + Realtime`) • Cloudinary  
> **Schema Reference:** [schema_design.md](file:///d:/Rentillect_fyp/schema_design.md) • **Modules Overview:** [Project_Description_and_Modules.md](file:///d:/Rentillect_fyp/Project_Description_and_Modules.md)

---

## 1. System Architecture & Service Boundaries

```mermaid
flowchart LR
    UI["Next.js 15 + MapLibre GL\n(Vercel — Free)"]
    SB["Supabase\n(Postgres + pgvector + Auth\n+ 4 Private Buckets + Realtime)"]
    API["Lightweight FastAPI\n(Vercel Fluid Compute — 2GB RAM\nZero PyTorch / Zero EasyOCR)"]
    ML["2-Stage Legal ML Service\n(Modal.com — T4 GPU\nScales to Zero)"]
    GEM["Google Gemini API\n(google-genai SDK:\nVision OCR + Structured JSON)"]
    CLD["Cloudinary\n(Public Listing Photos)"]

    UI <-->|"Auth (@supabase/ssr),\nRealtime Chat, Signed URLs"| SB
    UI <-->|"REST API + Bearer JWT"| API
    UI -->|"Listing Images (WebP)"| CLD
    API <-->|"SQL + pgvector RPC"| SB
    API <-->|"POST /embed & /rerank\n(X-Modal-Secret)"| ML
    API <-->|"CNIC OCR, Lease AI,\nMaintenance Triage"| GEM
```

### Salvage vs. Drop Policy (From Previous Repo `d:\Rentillect`)
| Action | Exact Assets |
|---|---|
| **Salvage** | `database/laws/*.pdf` authentic Pakistani statutes; city/sector names & coordinates from `002_comprehensive_pakistan_areas.py` (upgraded with Cantonment jurisdictions); regex patterns from `anonymize_lease_for_ai()`. |
| **Drop Permanently** | Committed `backend/.venv/`, Ownership Transfers (`transfers.py`), Property Manager RBAC, Reviews/Flagging, Orphaned Properties Admin panel, 1,242-line `lease_ai_service.py` monolith, hardcoded `"90% Compliant"` fallbacks, EasyOCR, and TF-IDF MLP embedder. |

---

## 2. Environment Variables & Package Blueprint

### Environment Files (`.env.example` — NEVER commit real `.env`)

**`frontend/.env.local`**
```env
NEXT_PUBLIC_SUPABASE_URL=https://<project>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon-key>
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_CLOUDINARY_CLOUD_NAME=<cloud-name>
NEXT_PUBLIC_CLOUDINARY_UPLOAD_PRESET=rentillect-listings
NEXT_PUBLIC_MAP_STYLE_URL=https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json
```

**`backend/.env`**
```env
ENV=development
CORS_ORIGINS=http://localhost:3000
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_JWT_SECRET=<jwt-secret>
GEMINI_API_KEY=<ai-studio-key>
GEMINI_OCR_API_KEY=<optional-separate-ocr-ai-studio-key>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODELS=gemini-3.1-flash-lite,gemini-3.5-flash
MODAL_ML_URL=https://<workspace>--rentillect-ml-api.modal.run
MODAL_API_SECRET=<shared-random-secret>
CLOUDINARY_CLOUD_NAME=<cloud-name>
CLOUDINARY_API_KEY=<key>
CLOUDINARY_API_SECRET=<secret>
```

**`modal_ml/` (Modal Secrets: `rentillect-ml-secret`)**
```env
MODAL_API_SECRET=<same-shared-random-secret>
HF_TOKEN=<huggingface-read-token-for-private-weights>
BI_ENCODER_REPO=<your-hf-user>/rentillect-pak-legal-e5-base
RERANKER_REPO=<your-hf-user>/rentillect-pak-legal-reranker
```

### Exact Dependencies
* **`backend/requirements.txt` (Vercel Fluid Compute — Zero PyTorch):**
  `fastapi`, `uvicorn[standard]`, `pydantic>=2.9`, `pydantic-settings`, `supabase`, `PyJWT[crypto]`, `httpx`, `python-multipart`, `python-dateutil`, `google-genai`, `opencv-python-headless`, `numpy`, `rapidfuzz`, `pymupdf`, `reportlab`, `cloudinary` (`pytest` and `pytest-asyncio` live in `backend/requirements-dev.txt`)
* **`modal_ml/requirements.txt` (Modal.com Only):**
  `fastapi`, `torch`, `sentence-transformers`, `transformers`, `huggingface-hub`, `sentencepiece`
* **`frontend/package.json`:**
  `next@15`, `react`, `typescript`, `tailwindcss`, `shadcn/ui` (Radix + `class-variance-authority` + `clsx` + `tailwind-merge`), `@supabase/supabase-js`, `@supabase/ssr`, `react-hook-form`, `@hookform/resolvers`, `zod`, `@tanstack/react-query`, `zustand`, `maplibre-gl`, `lucide-react`, `react-markdown`, `vitest` (devDependency for parameterized unit tests)

---

## 3. Monorepo Directory Structure

```text
d:\Rentillect_fyp\
├── .gitignore
├── README.md
├── Project_Description_and_Modules.md
├── schema_design.md
├── implementation_plan.md
├── database\
│   ├── migrations\
│   │   ├── 001_initial_schema.sql
│   │   ├── 002_rls_policies.sql
│   │   └── 003_harden_rls_policies.sql
│   ├── seeds\
│   │   ├── 000_seed_admin.py
│   │   ├── 001_cities_areas_jurisdictions.sql
│   │   ├── 002_vendors.sql
│   │   ├── 003_demo_accounts_and_listings.py
│   │   └── 004_seed_law_embeddings.py
│   └── laws\
├── ml_training\
│   ├── 01_build_legal_corpus.py
│   ├── 02_generate_pairs.py
│   ├── 03_train_bi_encoder.ipynb
│   ├── 04_train_reranker.ipynb
│   ├── 05_evaluate_ablation.py
│   ├── 06_benchmark_lease_audit.py
│   └── adversarial_contracts.py
├── modal_ml\
│   ├── app.py
│   ├── verify_deployment.py
│   └── requirements.txt
├── scripts\
│   └── verify_e2e_viva.py
├── backend\
│   ├── vercel.json / .vercelignore / requirements.txt / requirements-dev.txt
│   ├── app\
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── dependencies.py
│   │   ├── models\          (profile, property, application, verification, lease, compliance,
│   │   │                     lease_ai, payment, maintenance, chat, admin)
│   │   ├── routers\         (health, profiles, properties, applications, verifications, leases,
│   │   │                     compliance, lease_ai, payments, maintenance, chat, disputes, admin)
│   │   └── services\        (profile_service, property_service, application_service,
│   │                         quality_gate, verification_service, file_validation, lease_service,
│   │                         compliance_service, vault_service, pdf_generator, pii_scrubber,
│   │                         pdf_ingestor, modal_client, gemini_client, legal_retriever,
│   │                         lease_analyzer, payment_service, maintenance_agent,
│   │                         chat_service, admin_service)
│   └── tests\               (11 parameterized pytest suites including test_audit_regressions.py)
└── frontend\
    ├── .env.local.example
    └── src\
        ├── middleware.ts
        ├── app\
        │   ├── (public)\    page.tsx, login/, signup/, properties/, properties/[id]/
        │   └── (dashboard)\ layout.tsx, profile/, landlord/*, tenant/*, admin/*
        ├── components\      ui/, shell/, map/, properties/, applications/, verification/,
        │                    leases/, lease-ai/, payments/, maintenance/, chat/, admin/
        ├── lib\             supabase/client.ts, supabase/server.ts, api.ts, validators.ts,
        │                    mapGeoJson.ts, maplibre.ts, fileUpload.ts, demoAccounts.ts, *Meta.ts
        ├── stores\          useAuthStore.ts
        ├── types\           index.ts
        └── __tests__\       (11 parameterized Vitest suites including audit_regressions.test.ts)
```

---

## 4. Code Quality, Commenting & Parameterized Testing Standards

These rules apply across **every single phase** so the codebase stays easy for you to read, maintain, and defend in your FYP viva:

### A. Clean, Well-Commented Code Rules
1. **Module-Level Docstring:** Every Python file (`backend/`, `modal_ml/`, `ml_training/`) and TypeScript module (`frontend/src/lib/`, `components/`) starts with a concise header explaining **which Rentillect module it belongs to** and **what responsibility it owns**.
2. **Function & Class Docstrings:** Every service function, API route, and helper documents its purpose, key inputs/outputs, and any Pakistani legal/business rule enforced (e.g., *PRPA 2009 Sec. 5/9*, *E5 `"query: "` prefix requirement*, *self-dealing guard*).
3. **Intent-Focused Inline Comments:** Comment **why** non-obvious logic exists (thresholds, CNIC/IBAN regexes, jurisdiction routing, security checks)—avoid noisy comments that merely repeat syntax.
4. **No God-Files:** Keep every service and component cleanly scoped (**~150–250 lines max** per file). Split logically instead of creating monoliths.

### B. Parameterized Testing Standard (Mandatory in Every Phase)
All automated tests must be **data-driven / parameterized** rather than duplicating copy-pasted test functions:

* **Backend (`pytest` + `@pytest.mark.parametrize` in `backend/tests/`):**
  Every phase adds a parameterized test suite covering valid inputs, boundary values, edge cases, and failure/authorization paths:
  * **M1 (`test_profiles_and_auth.py`):** `@pytest.mark.parametrize` over valid/invalid Pakistani CNICs, `+92` phones, PK IBANs, role-grant attempts (confirming `admin` self-grant fails with `403`), and suspended-account rejection.
  * **M2 (`test_properties.py`):** `@pytest.mark.parametrize` over all 6 Pakistani jurisdictions (confirming Cantt areas auto-tag `cantonment` regardless of client payload), property filters, and `occupied` property delete blocks.
  * **M3 (`test_screening_and_verification.py`):** `@pytest.mark.parametrize` over Advisory Fit Score brackets (`<=0.30`, `0.35`, `0.45`, `0.55`, `0.70`, soft occupancy mismatch, missing guarantors, pending vs verified vs expired CNIC, confirming zero auto-rejections), OpenCV blur/glare boundary thresholds, expired CNIC rejection, and RapidFuzz `verified`/`flagged`/`rejected` verdict cutoffs (`>=85`, `60–84`, `<60`).
  * **M4 (`test_leases_and_compliance.py`):** `@pytest.mark.parametrize` over all 6 jurisdictions verifying exact checklist steps & statutory deadlines (`15d` Punjab, `2d` Sindh, `30d` ICT, `1d` KP, Cantonment, Balochistan), `>=12`-month Registration Act warning, and exact dynamic N-month `relativedelta` rent row generation (e.g., 3-, 6-, 11-, and 12-month leases including leap years & month-end dates).
  * **M5 (`test_lease_ai.py`):** `@pytest.mark.parametrize` over `pii_scrubber` redaction cases (CNIC with/without dashes, `+92`/landline phones, IBANs, names, street numbers) AND over the **10-Contract Adversarial Benchmark Suite** across all 6 jurisdictions.
  * **M6 (`test_payments_and_maintenance.py`):** `@pytest.mark.parametrize` over Security Deposit Settlement edge cases (zero deductions, partial deductions, deductions exceeding deposit clamped at `0`), rent receipt state transitions, and Maintenance Agent vendor-ranking + responsibility-to-deduction sync.
  * **M7 (`test_chat_and_admin.py`):** `@pytest.mark.parametrize` over chat room participant authorization (blocking non-participants & self-chat), full-text search queries, dispute escalation access, and Admin RBAC enforcement (`landlord`/`tenant` → `403`, `admin` → `200`).
* **Frontend (`Vitest` + `it.each(...)` in `frontend/src/__tests__/`):**
  * Parameterized `it.each` tests for Zod validators (`validators.ts` — CNIC, `+92` phone, IBAN, Marla/Kanal inputs), PKR currency formatting, and role-based route guards.

---

## 5. Detailed Phase-by-Phase Execution Plan

> **Working Rule:** Every phase builds Backend + Frontend together as a complete vertical slice. A phase's **Milestone Gate** is only complete when both manual checks **and** that phase's **parameterized `pytest` / `Vitest` suite** pass with zero failures.

---

### Phase 0 — Milestone M0: Foundation, Database Migrations & Seed Data

#### Tasks
1. **Git & Workspace Initialization**
   - Create root `.gitignore` ignoring `.venv/`, `venv/`, `node_modules/`, `.next/`, `__pycache__/`, `.env`, `.env.local`, `*.pyc`, `*.pt`, `.DS_Store`.
   - Initialize `backend/` (Python 3.11+ venv + `requirements.txt` + `app/main.py` + `app/config.py` + `app/routers/health.py`).
   - Initialize `frontend/` (`create-next-app@15` with App Router, TypeScript, Tailwind CSS, `src/` directory, shadcn/ui init).
2. **Supabase Database & Storage**
   - Enable `pgcrypto` and `vector` extensions in Supabase Dashboard.
   - Author `database/migrations/001_initial_schema.sql` from [schema_design.md](file:///d:/Rentillect_fyp/schema_design.md) (all enums, 23 tables, partial unique indexes, GIN/HNSW indexes, `match_law_provisions` and `match_lease_clauses` RPCs).
   - Author `database/migrations/002_rls_policies.sql` enforcing the exact RLS Matrix from [schema_design.md](file:///d:/Rentillect_fyp/schema_design.md) (including `updated_at` trigger function).
   - Create 4 **private** Storage buckets: `verification-docs`, `leases`, `vault`, `chat-attachments`.
   - Enable Supabase Realtime replication on `chat_messages`.
3. **Seed Reference Data (All 6 Pakistani Legal Regimes)**
   - `001_cities_areas_jurisdictions.sql`:
     - **Islamabad (`islamabad`):** E-7, E-11, F-6, F-7, F-8, F-10, F-11, G-6, G-8, G-9, G-10, G-11, H-8, I-8, I-10, Bahria Enclave, DHA Islamabad (ICT sectors).
     - **Rawalpindi (`punjab` + `cantonment`):** Satellite Town, Bahria Town Phase 1–8 (`punjab`); **Rawalpindi Cantt, Chaklala Scheme III, Saddar Cantt, Askari 1–14** (`cantonment`).
     - **Lahore (`punjab` + `cantonment`):** Gulberg, Johar Town, Model Town, Bahria Town, Wapda Town (`punjab`); **Lahore Cantt, DHA Phase 1–6 (Cantt Board), Walton Cantt** (`cantonment`).
     - **Karachi (`sindh` + `cantonment`):** Gulshan-e-Iqbal, PECHS, Nazimabad, Bahria Town Karachi (`sindh`); **Clifton Cantt, DHA Karachi (CBC), Malir Cantt, Faisal Cantt** (`cantonment`).
     - **Peshawar (`kpk` + `cantonment`):** Hayatabad, University Town (`kpk`); **Peshawar Cantt** (`cantonment`).
     - **Quetta (`balochistan` + `cantonment`):** Jinnah Town, Model Town (`balochistan`); **Quetta Cantt** (`cantonment`).
   - `002_vendors.sql`: Seed 36 realistic Pakistani technicians across `plumbing`, `electrical`, `hvac_ac`, `structural_seepage`, `gas_geyser`, `carpentry`, mapped to the seeded cities & sectors.
   - Seed 1 initial `admin` user in Supabase Auth + `profiles` + `user_roles (role='admin')`.
4. **Cloudinary Setup:** Create unsigned upload preset `rentillect-listings` (WebP auto-format, max width 1920px).

#### Milestone M0 Gate
- [ ] `GET http://localhost:8000/api/v1/health` returns `{"status": "ok", "db": "connected", "cities_count": 6}`.
- [ ] `http://localhost:3000` boots cleanly and verifies CORS against FastAPI.
- [ ] All 23 tables, RLS policies, 4 private buckets, and 6-jurisdiction area seeds exist in Supabase.

---

### Phase 1 — Milestone M1: Identity, Dual-Role Auth & App Shell *(Module 1)*

#### Backend Endpoints & Logic
| Endpoint | Auth | Behavior |
|---|---|---|
| `GET /api/v1/profiles/me` | Any Auth | Returns `profile` + `roles[]` + active dashboard summary counts. Auto-creates `profiles` row on first login if triggered after Supabase signup. |
| `PATCH /api/v1/profiles/me` | Any Auth | Validates Pakistani CNIC (`^\d{5}-\d{7}-\d$`), phone (`^(\+92|0)3\d{9}$`), `father_or_husband_name`, `permanent_address`, optional `bank_name` & `iban` (`^PK\d{2}[A-Z0-9]{20}$`). |
| `POST /api/v1/profiles/me/roles` | Landlord / Tenant | Grants the 2nd role (`landlord` or `tenant`). **Strictly rejects `role='admin'`** with `403`. |

* **`backend/app/dependencies.py` Rules:**
  1. Extracts `Authorization: Bearer <token>`, validates JWT signature & expiry using `SUPABASE_JWT_SECRET` (or Supabase JWKS).
  2. Fetches `profiles` + `user_roles`. If `account_status == 'suspended'`, returns `403 {"detail": "Account suspended", "reason": ...}`.
  3. Provides `get_current_user` and `require_role(*allowed_roles)` dependencies.

#### Frontend Routes & Components
| Route / Component | Purpose |
|---|---|
| `src/middleware.ts` | Uses `@supabase/ssr` to refresh session cookies and redirect unauthenticated users away from `/landlord/*`, `/tenant/*`, `/admin/*`, `/profile`. |
| `/signup` | Public signup (Full Name, Email, Password, Role Picker: **Landlord** or **Tenant** — never Admin). Calls Supabase `auth.signUp()` then initializes profile + role via FastAPI. |
| `/login` | Shared login for Landlord, Tenant, and Admin. Reads `/profiles/me` roles and redirects: `admin → /admin/disputes`, `landlord → /landlord`, `tenant → /tenant`. |
| `/profile` | Pakistani Profile & Banking form (React Hook Form + Zod) + **"Enable Landlord / Tenant Mode"** button for dual-role users. |
| `AppShell`, `Sidebar`, `RoleSwitcher` | Role-adaptive navigation. Dual-role users see `Landlord View ⇄ Tenant View` switcher in the sidebar header. Admin sees dedicated 3-item Admin sidebar. |

#### Milestone M1 Gate
- [ ] User signs up as Tenant → completes CNIC/address → clicks "Enable Landlord Mode" → switches cleanly between `/tenant` and `/landlord` without re-logging in.
- [ ] Seeded Admin logs in at `/login` → lands on `/admin/disputes`; regular Landlord/Tenant hitting `/admin/*` or `/api/v1/admin/*` gets `403 Forbidden`.

---

### Phase 2 — Milestone M2: Pakistani Property Hub & MapLibre GL *(Module 2)*

#### Backend Endpoints & Logic
| Endpoint | Auth | Behavior |
|---|---|---|
| `GET /api/v1/locations/cities` | Public | Returns cities with `center_lat`, `center_lng`. |
| `GET /api/v1/locations/cities/{city_id}/areas` | Public | Returns areas with `jurisdiction`, `center_lat`, `center_lng`. |
| `GET /api/v1/properties` | Public | Paginated search (`city_id`, `area_id`, `jurisdiction`, `property_type`, `occupancy_preference`, `electricity_meter`, `min_rent`, `max_rent`, `bedrooms`, `is_furnished`). Returns `status='active'` with cover image & area/city names. |
| `GET /api/v1/properties/map-pins` | Public | Lightweight unpaginated coordinate + PKR price pin payload for WebGL clustered MapLibre GL discovery (`mapGeoJson.ts`). |
| `GET /api/v1/properties/{id}` | Public | Full property details + images + owner name/phone + `jurisdiction` + coordinates. |
| `GET /api/v1/properties/mine` | Landlord | All listings owned by current landlord (any status). |
| `POST /api/v1/properties` | Landlord | Creates listing. **Server-side rule:** looks up `areas.jurisdiction` by `area_id` and writes `properties.jurisdiction` automatically (ignores any client value). |
| `PATCH /api/v1/properties/{id}` | Owner | Updates listing; re-syncs `jurisdiction` if `area_id` changed. |
| `DELETE /api/v1/properties/{id}` | Owner | Soft delist (`status='delisted'`). Blocks if `status='occupied'`. |
| `POST /api/v1/properties/{id}/images` | Owner | Saves Cloudinary `cloudinary_url` + `cloudinary_public_id` (first photo defaults `is_cover=true`). |
| `DELETE /api/v1/properties/{id}/images/{img_id}` | Owner | Deletes image from both Cloudinary API and `property_images`. |

#### Frontend Routes & Components
| Route / Component | Purpose |
|---|---|
| `components/map/MapPinPicker.tsx` | **MapLibre GL JS** map (`basemaps.cartocdn.com/gl/voyager-gl-style/style.json`). Automatically `flyTo`s when user selects City → Area; draggable marker updates `latitude`/`longitude`. |
| `components/map/PropertiesMapView.tsx` | Full interactive MapLibre GL discovery map with **WebGL clustered property dots** (`mapGeoJson.ts`), PKR price pins synced with property cards, and popup previews. |
| `/landlord/properties` | Landlord's property inventory with status badges (`active`, `occupied`, `draft`, `delisted`) & quick links. |
| `/landlord/properties/new` & `[id]/edit` | Clean 4-step Zod-validated wizard: **1. Type & Pakistani Specs** (*Upper/Lower Portion, House, Flat, Annex, Hostel; Marla/Kanal/Sq.Yd; Separate/Shared Elec & Gas meters; Occupancy Preference*) → **2. Location & Map Pin** (auto-displays detected Legal Regime badge, e.g., *Cantonments Rent Restriction Act, 1963*) → **3. Rent & Terms** (*Rent PKR, Security Months, Advance Months, Society Maintenance Fee, Amenities*) → **4. Cloudinary Photos**. |
| `/properties` & `/properties/[id]` | Public discovery grid + Split Map view + Property Detail page (gallery lightbox, meter & amenity badges, jurisdiction tag, MapLibre map, **"Apply for Tenancy"** CTA). |

#### Milestone M2 Gate
- [ ] Listing an Upper Portion in `Rawalpindi Cantt` automatically sets `jurisdiction = 'cantonment'`; listing a Flat in `E-11 Islamabad` sets `jurisdiction = 'islamabad'`.
- [ ] MapLibre GL map renders smoothly with zero API key errors, filters work (`Family Only` + `Separate Meter` + `PKR range`), and Cloudinary upload/delete cleans up both DB and cloud.

---

### Phase 3 — Milestone M3: Applicant Screening & AI CNIC Verification *(Modules 3 & 4)*

#### Exact Business Algorithms (No Ambiguity)

1. **Advisory Low-Potency Pakistani Fit Score (0–100) — `application_service.py`:**
   - **Design Principle (Low Potency / Zero Gatekeeping):** Because Pakistani landlords often receive only 1–2 applications over long vacancy windows, the score is **strictly advisory**—it never auto-rejects an applicant or blocks **"Accept & Draft 11-Month Lease"**. It acts as a tie-breaker sort when multiple applicants exist and displays neutral factual readiness pills (`CNIC Verified`, `Rent-to-Income %`, `2 Witnesses Ready`) ahead of the muted numeric score (`Strong Match` / `Good Match` / `Review Recommended`).
   - **Affordability (35 pts — Calibrated to PBS HIES 2024–25 [~25.72% national / ~28.6% urban housing+utilities share], UN-Habitat SDG 11.1.1 & HUD [30% cost-burden / 50% severe burden], and State Bank of Pakistan DBR Regulations [40% consumer / 50% conservative bank / 65% housing finance ceiling]):** `ratio = property.rent_amount / application.monthly_income` (if `monthly_income == 0`, defaults to lowest soft band `12`)
     - `ratio <= 0.30` → `35` *(UN-Habitat / PBS HIES comfort band)*
     - `<= 0.40` → `30` *(Within SBP 40% Consumer Finance DBR cap)*
     - `<= 0.50` → `24` *(Within SBP 50% conservative housing cap / HUD severe burden line)*
     - `<= 0.65` → `18` *(Within SBP 65% Housing Finance regulatory ceiling)*
     - `> 0.65` → `12` *(Soft floor with advisory note to confirm household/sponsor income — never 0)*
   - **Identity Verification Readiness (25 pts — NADRA Smart CNIC & Provincial Temporary Residents / Security Acts, live-updated by Module 4):**
     - `cnic_front` + `cnic_back` both `verified` → `25` | `flagged` (needs visual check) → `15` | `pending` (not uploaded yet) → `12` *(neutral starting point)* | `rejected` / expired CNIC → `0` *(the only hard legal warning, since Police Registration requires a valid CNIC)*
   - **Lease-Ready Info & 2-Witness Completeness (20 pts — PRPA 2009 Sec. 6 & KP Rented Buildings Security Act 2014):**
     - Valid `income_source` + `employer_or_institution` (`10 pts`) + 2 guarantors/witnesses with valid 13-digit CNICs (`10 pts`; 1 guarantor = `6 pts`)
   - **Listing Occupancy Alignment (20 pts — Landlord Preference):**
     - `property.occupancy_preference == 'any'` OR matches `application.occupancy_type` → `20`; different preference → `10` *(soft mismatch note instead of `0`, so single applicants aren't harshly penalized)*

2. **Module 4 Verification Pipeline — `quality_gate.py` + `verification_service.py`:**
   - **Step 1 — OpenCV Quality Gate (`opencv-python-headless`):**
     - Decode bytes via `cv2.imdecode`.
     - **Blur check:** `laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()`. Fail if `< 80.0` → `"Image is too blurry; hold camera steady."`
     - **Glare check:** `glare_ratio = np.mean(gray > 245)`. Fail if `> 0.08` (8% blown-out pixels, typical of Smart CNIC flash reflection) → `"Heavy glare detected; avoid direct flash on glossy CNIC."`
     - **Resolution check:** Fail if `width < 500 or height < 300`.
     - If failed: return `422` with `quality_issues[]` immediately (**zero Gemini tokens wasted!**).
   - **Step 2 — Gemini Vision Structured Extraction (`google-genai`):**
     - Upload approved image to private Supabase Storage `verification-docs/{tenant_id}/{application_id}/{doc_type}.jpg`.
     - Call `gemini-2.5-flash` with Pydantic `response_schema=CNICExtractionResult`:
       `{ full_name, father_or_husband_name, cnic_number, date_of_birth, date_of_expiry, permanent_address, confidence }` (or `IncomeProofExtractionResult` for `income_proof`).
     - Validate `cnic_number` against `^\d{5}-\d{7}-\d$`; parse `date_of_expiry` and set `is_cnic_expired = (expiry < today)`.
   - **Step 3 — RapidFuzz Cross-Reference & Auto-Verdict:**
     - Compare `extracted.full_name` vs `profile.full_name` (`fuzz.token_sort_ratio`, normalizing `Mohd`/`M.` → `Muhammad`).
     - Compare `extracted.cnic_number` vs `profile.cnic` (exact strip-dash match: 100 or 0).
     - Compare `extracted.father_or_husband_name` vs `profile.father_or_husband_name` (if present).
     - **Verdict rules:**
       - If `is_cnic_expired == True` OR `cnic_exact == 0` OR `name_ratio < 60` → `status = 'rejected'`
       - Else if `name_ratio >= 85` AND `cnic_exact == 100` → `status = 'verified'`
       - Else → `status = 'flagged'` (needs landlord manual check)
     - **Side-effect:** Automatically recalculates `applications.match_score` (and `score_breakdown`) and moves `applications.status` from `submitted` → `verifying_docs` → `shortlisted` (if verified). Never auto-rejects the application itself; if a document is `rejected`, the tenant can re-upload and the landlord retains full manual override/accept control.

#### Backend Endpoints
| Endpoint | Auth | Behavior |
|---|---|---|
| `POST /api/v1/applications` | Tenant | Blocks self-dealing (`applicant_id == property.owner_id` → `400`). Validates 2 guarantors, calculates initial Fit Score. |
| `GET /api/v1/applications/mine` | Tenant | Lists tenant's applications + attached verification statuses. |
| `GET /api/v1/landlord/applications` | Landlord | Lists all applications across landlord's properties, sorted by `match_score DESC`. |
| `PATCH /api/v1/applications/{id}/status` | Owner / Tenant | Tenant can only `withdraw`; Landlord can move to `shortlisted`, `accepted`, `rejected`. |
| `POST /api/v1/applications/{id}/verifications` | Applicant | Multipart upload (`document_type`, `file`) → runs OpenCV → Private Storage → Gemini Vision → RapidFuzz → updates Fit Score. |
| `GET /api/v1/applications/{id}/verifications` | Applicant / Owner | Returns verification records + 5-minute **signed URLs** for viewing private CNIC images. |
| `PATCH /api/v1/verifications/{id}/override` | Property Owner | Landlord manual override (`verified` / `rejected`) + `review_notes` → recalculates Fit Score. |

#### Frontend Routes & Components
* `ApplicationModal` (on `/properties/[id]`): Pakistani fields (*Occupancy Type, Household Size, Income Source [Salaried/Business/Freelancer/Student-Sponsored], Monthly Income PKR, 2 Guarantors with CNICs*) → redirects immediately to Document Upload step.
* `VerificationUploader`: Drag-and-drop for **CNIC Front**, **CNIC Back**, and **Income Proof** with instant blur/glare warning banner if OpenCV rejects an image.
* `/tenant/applications`: Visual pipeline progress bar (`Submitted → Verifying Docs → Shortlisted → Accepted`).
* `/landlord/applications`: Applicant cards prioritizing **factual readiness chips** (`CNIC Verified`, `Rent-to-Income %` with PBS/SBP context, `2 Witnesses Ready`) with a muted **Advisory Match** badge (used only as a tie-breaker sort when multiple applications exist) + **Side-by-Side Verification Drawer** highlighting field mismatches in green/red + manual override + always-enabled **"Accept & Draft 11-Month Lease"** button.

#### Milestone M3 Gate
- [ ] Self-dealing blocked when dual-role user tries applying to own property.
- [ ] Blurry or flash-glared CNIC photo fails OpenCV gate with clear reason; clean Smart CNIC extracts fields accurately, flags expired cards, cross-checks via RapidFuzz, and dynamically updates the applicant's Advisory Fit Score (`pending` 12 → `verified` 25 pts) without ever blocking landlord acceptance.

---

### Phase 4 — Milestone M4: Flexible-Term Lease & Dynamic Compliance Vault *(Module 5)*

#### Exact Jurisdiction Compliance Checklist Seed Map (`compliance_service.py`)
When a lease is drafted (defaulting to `application.intended_months` / 11 months, supporting any term from 1 to 60 months), the backend automatically inserts `compliance_checklists` rows matching `lease.jurisdiction` (all provincial/cantonment rent & police registration rules still apply to short-term `< 11`-month tenancies):

| Jurisdiction | Auto-Seeded Mandatory Steps (`step_key` → Legal Reference & Deadline) |
|---|---|
| **`punjab`** | 1. `estamp_challan_32a` (*Stamp Act 1899 — Purchase Punjab E-Stamp Challan 32-A*)<br>2. `witness_signatures` (*2 Adult Witnesses with CNICs signed*)<br>3. `rent_registrar_filing` (*PRPA 2009 Sec. 5 & 9 — Avoids 10% Landlord / 5% Tenant Tribunal Fine*, 15 days)<br>4. `punjab_police_app` (*Punjab Info. of Temporary Residents Act 2015 — Police App / Khidmat Markaz*, 15 days)<br>5. `move_in_meters` (*Record Initial LESCO/MEPCO & SNGPL Meter Readings*) |
| **`sindh`** | 1. `stamp_paper` (*Sindh Stamp Paper Execution*)<br>2. `witness_signatures` (*2 Adult Witnesses with CNICs*)<br>3. `srpo_attestation` (*SRPO 1979 Sec. 5 — Attestation by Rent Controller / Civil Judge / Magistrate*)<br>4. `sindh_trust_portal` (*Sindh Info. of Temporary Residents Act 2015 — TRUST Portal*, **2 days / 48 hrs**)<br>5. `move_in_meters` (*Record Initial K-Electric & SSGC Meter Readings*) |
| **`islamabad`** | 1. `stamp_paper` (*ICT Stamp Paper Execution*)<br>2. `witness_signatures` (*2 Adult Witnesses with CNICs*)<br>3. `ict_rent_controller` (*IRRO 2001 / Amendment Act 2021 — Submit to Rent Controller*, **30 days**)<br>4. `ict_police_verification` (*ICT Police Tenant Registration — Online / Khidmat Markaz F-6*)<br>5. `move_in_meters` (*Record Initial IESCO & SNGPL Meter Readings*) |
| **`kpk`** | 1. `estamp_kp` (*KP E-Stamp Paper Execution*)<br>2. `two_cnic_references` (*KP Rented Buildings Security Act 2014 — 2 Verified References with CNICs*)<br>3. `kp_police_24h` (*KP Security Act 2014 — Submit Agreement & CNICs to Local Police Station*, **1 day / 24 hrs**)<br>4. `move_in_meters` (*Record Initial PESCO & SNGPL Meter Readings*) |
| **`balochistan`** | 1. `stamp_paper` (*Balochistan Stamp Paper Execution*)<br>2. `witness_signatures` (*2 Adult Witnesses with CNICs*)<br>3. `police_intimation` (*Local Police Station Tenant Intimation*)<br>4. `move_in_meters` (*Record Initial QESCO & SSGC Meter Readings*) |
| **`cantonment`** | 1. `stamp_paper` (*Stamp Paper under Cantonments Rent Restriction Act, 1963*)<br>2. `witness_signatures` (*2 Adult Witnesses with CNICs*)<br>3. `cantt_board_intimation` (*Cantonment Board / Rent Controller Record Filing*)<br>4. `police_verification` (*Local Cantt Police Station Verification*)<br>5. `move_in_meters` (*Record Initial Utility Meter Readings*) |

*(Plus an automatic warning step `sub_registrar_registration` if `duration_months >= 12`, citing **Registration Act, 1908 Sec. 17**! Terms `< 12` months—including 3-, 6-, 9-, and 11-month leases—remain exempt from Sub-Registrar registration while keeping provincial rent/police checklists active.)*

#### ReportLab PDF Generator (`pdf_generator.py` — 4 Auto-Filled Templates)
1. **Dynamic-Term *Kiraya Nama* Draft (default 11 months, supports 1–60 months):** Auto-populates dynamic term title (e.g., *"6-Month"* or *"11-Month Kiraya Nama"*), Landlord & Tenant full names, father's names (from M4 OCR!), CNICs, permanent addresses, Landlord Bank/IBAN (PRPA Sec. 6), exact property specs & meter setup (M2), rent/security/advance/escalation clause (fixed for `< 12`-month terms; `annual_increment_pct` applies on renewal or `>= 12`-month terms), adjustable `notice_period_days` (default 30 days, capped cleanly for short 1–2 month stays), **jurisdiction-specific Governing Law clause**, and **2 Witness signature blocks pre-filled from M3 guarantors**.
2. **Police Tenant Registration Data Sheet:** Clean printable packet ready for Khidmat Markaz / Police Station / TRUST portal.
3. **Notice to Vacate:** Legal notice citing lease dates, agreed `notice_period_days`, handover protocol, and security deposit refund expectation.
4. **Lease Renewal & Rent Escalation Offer:** Auto-calculates new PKR monthly rent for the next agreed renewal term (defaulting to the prior lease duration or 11 months).

#### Backend Endpoints
| Endpoint | Auth | Behavior |
|---|---|---|
| `POST /api/v1/leases` | Landlord | Converts accepted application → creates `draft` lease for `duration_months` (defaults to `application.intended_months` / 11, computed via `relativedelta(months=duration_months)`), auto-rejects competing open apps, seeds jurisdiction `compliance_checklists` (plus Registration Act Sec. 17 warning if `>= 12` months), creates `chat_rooms` row, generates dynamic *Kiraya Nama* draft PDF in `leases` bucket. |
| `POST /api/v1/leases/{id}/upload-signed` | Landlord | Uploads signed E-Stamp PDF → sets `lease.status='active'`, `property.status='occupied'`, generates **all `N` monthly `rent_payments` rows matching the lease duration cleanly via `relativedelta`**, saves copy to `vault_documents`, and triggers M6 AI ingestion (background task). |
| `GET /api/v1/leases` & `GET /api/v1/leases/{id}` | Landlord / Tenant | Lists or retrieves lease with property, parties, checklist, vault docs, and signed PDF download URL. |
| `POST /api/v1/leases/{id}/notices` | Landlord / Tenant | Generates selected notice PDF via `ReportLab`, stores in `vault_documents`, posts `notice_card` into M9 Chat. |
| `PATCH /api/v1/compliance/{step_id}` | Landlord / Tenant | Marks checklist item complete + optional proof file upload into `vault_documents`. |
| `GET/POST/DELETE /api/v1/leases/{id}/vault` | Landlord / Tenant | Private vault document manager returning short-lived signed URLs. |

#### Frontend Routes
* `/landlord/leases`, `/landlord/leases/[id]`, `/tenant/lease` — Unified **Lease Workspace** with tabs: **1. Agreement & Vault**, **2. Jurisdiction Compliance Checklist**, **3. Smart Lease AI (M5)**, **4. Rent & Handover (M6)**, **5. Maintenance (M6)**.

#### Milestone M4 Gate
- [ ] Accepting an applicant generates a pre-filled dynamic-term *Kiraya Nama* PDF (e.g., 6-month or 11-month) with verified CNICs, father's names, Landlord IBAN, 2 witnesses, and the exact governing statute for that property's jurisdiction.
- [ ] Compliance checklist dynamically changes between Punjab, Sindh, Islamabad, KP, and Cantonment leases (and adds the Registration Act Sec. 17 warning step when duration is `>= 12` months).
- [ ] Uploading signed PDF activates the lease, marks property `occupied`, and generates the exact `N` accurate monthly `rent_payments` rows matching the lease duration (e.g., 6 rows for a 6-month lease, 11 rows for an 11-month lease).

---

### Phase 5 — Milestone M5: Colab Pro 2-Stage Legal ML, Modal Service & Smart Lease AI *(Module 6)*

#### Part 5A — Colab Pro 2-Stage Fine-Tuning (`ml_training/`)
1. **Legal Corpus Construction (`01_build_legal_corpus.py`):**
   - Collect all authentic primary statute PDFs into `database/laws/` (Punjab PRPA 2009 + PITRA 2015, Sindh SRPO 1979 + SITRA 2015, Islamabad IRRO 2001 + 2021 Amendment, KP WP-1959 + Security Act 2014, Balochistan 1959 + Security Act 2015, **Cantonments Rent Restriction Act 1963**, Transfer of Property Act 1882 Sec. 105–116, Registration Act 1908 Sec. 17/49, Stamp Act 1899, Contract Act 1872, Illegal Dispossession Act 2005, Specific Relief Act 1877, Qanun-e-Shahadat 1984, ETO 2002 + key Supreme Court precedents).
   - Chunk at the **individual statutory section level** → **248 structured JSON chunks** (`{id, jurisdiction, statute_name, section_number, title, category, content, is_precedent}`).
2. **Contrastive Dataset with Hard Negatives (`02_generate_pairs.py`):**
   - Build **1,500–2,000 query–section pairs** covering **English legal phrasing + colloquial Roman Urdu** (*"bijli ka meter kat sakta hai?", "kiraya kitna barh sakta hai?", "11 mahine ke baad security refund"*).
   - For every query, explicitly mine **cross-jurisdiction hard negatives** (e.g., an Islamabad eviction query gets Punjab PRPA Sec. 15 and Sindh SRPO Sec. 15 as hard negatives!).
   - Split strictly **80% train / 20% validation** (stratified across all 6 jurisdictions, zero leakage!).
3. **Stage 1 Bi-Encoder Training (`03_train_bi_encoder.ipynb` on Colab Pro L4/A100):**
   - Base model: **`intfloat/multilingual-e5-base`** (768-dim).
   - **CRITICAL E5 Rule:** Prefix all queries with `"query: "` and all statutory passages with `"passage: "` during both training and inference!
   - Loss: `CachedMultipleNegativesRankingLoss` (effective batch size 64–128), `lr=2e-5`, 4–5 epochs, cosine warmup. Push weights to private Hugging Face repo.
4. **Stage 2 Cross-Encoder Reranker (`04_train_reranker.ipynb` on Colab Pro):**
   - Base model: **`BAAI/bge-reranker-v2-m3`** (568M multilingual XLM-RoBERTa-large reranker; upgraded from `mmarco-mMiniLMv2-L12-H384-v1` after ablation showed BGE-v2-M3 lifted 2-stage MRR@5 to `76.8%` / Recall@3 to `88.2%` / Recall@5 to `93.7%`).
   - Train on `(query, positive_section, label=1.0)` + `(query, hard_negative_section, label=0.0)` with `BCEWithLogitsLoss`, `lr=1e-5`, 3 epochs (best checkpoint selected at Epoch 2: `95.59%` val accuracy / `91.23%` F1). Push weights to private Hugging Face repo.
5. **Thesis Evaluation (`05_evaluate_ablation.py`):**
   - Run 4-way benchmark on the held-out 20% validation set:
     1. *BM25 / TF-IDF Baseline*
     2. *Zero-Shot `intfloat/multilingual-e5-base`*
     3. *Fine-Tuned Pakistani Legal Bi-Encoder*
     4. *Fine-Tuned Bi-Encoder + Fine-Tuned Cross-Encoder Reranker*
   - Save exact `MRR@5`, `NDCG@5`, `Recall@1`, `Recall@3` tables + publication-ready plots for Chapter 4 of your FYP report.

#### Part 5B — Modal.com ML Microservice (`modal_ml/app.py`)
* Deployed via `modal deploy modal_ml/app.py` on an **Nvidia T4 GPU container (`gpu="T4"`, fp16, `scaledown_window=180`)** with cached HF weights in a Modal Volume (`rentillect-hf-cache`) so inference is sub-second while scaling to zero when idle.
* Secured via `X-Modal-Secret` header (constant-time comparison).
* **2 Endpoints:**
  - `POST /embed`: `{ "texts": ["..."], "mode": "query" | "passage" }` → prepends `"query: "` or `"passage: "`, returns `{ "embeddings": [[768 floats], ...] }`.
  - `POST /rerank`: `{ "query": "...", "passages": ["..."], "top_k": 3 }` → returns `{ "results": [{"index": 2, "score": 0.94}, ...] }`.
* Run `database/seeds/004_seed_law_embeddings.py` to embed all **248 statutory chunks** via Modal `/embed` and insert them into `rental_law_provisions` in Supabase `pgvector`.

#### Part 5C — FastAPI Smart Lease AI (4 Clean Modular Services)
1. **`pii_scrubber.py`:** Redacts Pakistani 13-digit CNICs, `+92`/landline phones, emails, PK IBANs, party names, and street/house numbers before storing `lease_clauses` or calling Gemini.
2. **`pdf_ingestor.py`:**
   - Extracts text per page using `PyMuPDF` (`fitz`).
   - **Scanned Stamp-Paper Detection:** If a page yields `< 50 characters` of digital text, renders page at 200 DPI PNG and transcribes via Gemini Vision (using dedicated `GEMINI_OCR_API_KEY` if configured, with ordered model fallback chain).
   - Splits into numbered clauses, scrubs PII via `pii_scrubber`, calls Modal `/embed` (`mode="passage"`), and stores rows in `lease_clauses`.
3. **`legal_retriever.py`:**
   - Calls Modal `/embed` (`mode="query"`) → calls Supabase RPC `match_law_provisions(embedding, lease.jurisdiction, 10)` → sends Top-10 to Modal `/rerank` → returns Top-3 verified statutory sections!
4. **`lease_analyzer.py` (Strict Pydantic Structured Outputs — ZERO Fake Fallbacks, Works on Both Draft & Signed Leases):**
   - `GET /api/v1/leases/{id}/ai/state`: Returns cached Smart Lease AI state & anonymized clauses with zero LLM cost.
   - `POST /api/v1/leases/{id}/ai/ingest`: Runs `pdf_ingestor` on draft or signed PDF (also chained automatically on signed PDF upload).
   - `GET /api/v1/leases/{id}/ai/summary`: Generates/caches **3-Pillar Pakistani Rule Brief** (`financials`, `tenure_and_exit`, `restrictions_and_repairs`).
   - `POST /api/v1/leases/{id}/ai/search-clauses`: Semantic search via Modal `/embed` + `match_lease_clauses` RPC → highlights exact clauses in the UI.
   - `GET/POST /api/v1/leases/{id}/ai/qa`: Private per-party bilingual **English / Roman Urdu** Q&A grounded strictly in anonymized `lease_clauses` + top-3 retrieved statutes; rejects off-topic/prompt-injection queries; persists to `lease_qa_messages`.
   - `POST /api/v1/leases/{id}/ai/audit`: Extracts key risk clauses from `lease_clauses`, retrieves exact Top-3 jurisdiction-filtered statutes per clause via `legal_retriever`, runs Gemini Structured JSON (`LeaseComplianceAudit`: `health_score`, `overall_status`, `findings[]` with `clause_ref`, `statute_name`, `section_number`, `status: compliant|warning|violation`, `explanation`, `recommendation`), caches in `lease_ai_analyses`. **If Gemini/Modal fails → raises clean `503` (NEVER returns fake "90% Compliant").**

#### Part 5D — 12-Contract Adversarial Audit Benchmark (`ml_training/06_benchmark_lease_audit.py`)
Evaluated `POST /ai/audit` against **12 labeled ground-truth Pakistani leases** (10 adversarial contracts with 20 planted violations across all 6 jurisdictions — including a 24-month unregistered lease and a photographed scanned stamp-paper OCR lease — plus 2 clean compliant controls). Recorded results in [audit_benchmark_report.md](file:///d:/Rentillect_fyp/ml_training/results_audit/audit_benchmark_report.md): **100.0% Precision, 100.0% Recall, 100.0% F1**, **100.0% statutory citation accuracy**, **0 PII leaks**, and **0 cross-jurisdiction leaks**.

#### Milestone M5 Gate
- [ ] Fine-tuned 2-stage retriever outperforms both TF-IDF and zero-shot Base E5 on all validation metrics.
- [ ] Modal `/embed` & `/rerank` are live and authenticated; `rental_law_provisions` populated in `pgvector`.
- [ ] Smart Lease AI accurately flags planted violations across all 6 jurisdictions (including Cantonment routing & scanned photo PDFs) and answers Roman Urdu Q&A with exact clause citations.

---

### Phase 6 — Milestone M6: Rent Ledger, Handover, Security & Autonomous Maintenance *(Modules 7 & 8)*

#### Module 7: Rent Ledger, Handover & Security Settlement (`routers/payments.py`, `services/payment_service.py`)
| Endpoint | Auth | Behavior |
|---|---|---|
| `GET /api/v1/leases/{id}/payments` | Landlord / Tenant | Full monthly rent ledger matching the lease term with status, slip signed URL, and receipt PDF signed URL. |
| `POST /api/v1/payments/{id}/submit-proof` | Tenant | Uploads IBFT / Raast / EasyPaisa / Crossed Cheque slip (`payment_method`, `transaction_ref`, file) to private `vault` bucket → `status='pending_verification'` → posts `payment_card` to M9 Chat. |
| `POST /api/v1/payments/{id}/verify` | Landlord | Marks `paid` (or rejects back to `unpaid` with note) → `ReportLab` auto-generates **Official Statutory Rent Receipt PDF** into `vault_documents` → posts verified receipt `payment_card` to M9 Chat. |
| `POST /api/v1/leases/{id}/handovers` | Landlord / Tenant | Records `move_in` or `move_out` Electricity & Gas meter readings + photos (`utility_handovers`); other party clicks **Confirm** (`confirmed_by`, `confirmed_at`). |
| `POST /api/v1/leases/{id}/renew` | Landlord | Creates chained renewal (`parent_lease_id = old_lease.id`) for the landlord-selected duration (defaulting to prior term or 11 months) applying `annual_increment_pct` (default 10%). |
| `POST /api/v1/leases/{id}/settlement` | Landlord | Auto-computes `security_settlements`:<br>`unpaid_rent` = SUM of unpaid `rent_payments`<br>`utility_dues` = `move_out.pending_utility_dues`<br>`maintenance_deduction` = SUM of `maintenance_tickets.actual_cost` WHERE `deduct_from_security = TRUE AND status = 'completed'`<br>`net_refundable = MAX(0, held_deposit - unpaid_rent - utility_dues - maintenance_deduction - other_deductions)`<br>Generates downloadable **Security Settlement Statement PDF** (`ReportLab`). |
| `PATCH /api/v1/settlements/{id}/respond` | Tenant / Landlord | Tenant accepts proposed settlement (`accepted`) or escalates to Admin Dispute; Landlord marks `settled`. |

#### Module 8: Autonomous Maintenance & Repair Agent (`routers/maintenance.py`, `services/maintenance_agent.py`)
* **Exact Agentic Workflow (`POST /api/v1/leases/{id}/tickets`):**
  1. Tenant submits complaint (English or Roman Urdu) + optional photos (stored in private `chat-attachments`).
  2. **Step 1 — Lease & Law Lookup (Cross-Module Intelligence):** Calls `match_lease_clauses(complaint, lease_id, 3)` AND `legal_retriever.retrieve(complaint, lease.jurisdiction, 2)` to fetch the exact repair clauses from *this tenant's actual lease* + governing Pakistani statute.
  3. **Step 2 — Forced JSON Triage (`google-genai` Pydantic `MaintenanceTriageResult`):**
     ```json
     {
       "category": "structural_seepage",
       "urgency": "high",
       "responsibility": "landlord",
       "responsibility_reasoning": "Clause 6 of lease & PRPA 2009 Sec. 12 assign structural/roof seepage repairs to the Landlord.",
       "estimated_cost_min": 5000,
       "estimated_cost_max": 12000,
       "approval_draft": "Dear Landlord, your tenant reported ceiling water seepage..."
     }
     ```
  4. **Step 3 — Sector-Aware Vendor Matching:** Queries `vendors` WHERE `city_id = property.city_id AND specialty = category AND is_available = TRUE`, prioritizing `area.name = ANY(service_areas)` then `rating DESC`, returning top-3 ranked technicians and setting `recommended_vendor_id`.
  5. **Step 4 — Human-in-the-Loop Card:** Saves ticket with `status='awaiting_approval'` and posts an interactive `maintenance_card` to M9 Chat.
* **`PATCH /api/v1/tickets/{id}/decision` (Landlord):** Approve recommended vendor, assign custom vendor, or reject with reason (`approved → in_progress → completed`). On completion, logs `actual_cost` and sets `deduct_from_security = TRUE` if tenant-liable & landlord-paid (flows directly into M7!).

#### Milestone M6 Gate
- [ ] Tenant uploads IBFT slip → Landlord verifies → Official Rent Receipt PDF downloads with transaction reference & statutory header.
- [ ] Tenant reports *"ceiling se pani tapak raha hai"* → Agent cites actual lease clause + Pakistani law, assigns `landlord` responsibility, matches local sector technician, and Landlord approves in 1 click.
- [ ] Tenant-liable minor repair auto-populates `maintenance_deduction` in the Move-Out Security Settlement Calculator.

---

### Phase 7 — Milestone M7: Context-Aware Chat, Evidence Export & Lean Admin *(Module 9 + Admin)*

#### Module 9: Context-Aware Chat & Evidence Hub (`routers/chat.py`, `services/chat_service.py`)
| Endpoint | Auth | Behavior |
|---|---|---|
| `GET /api/v1/chat/rooms` | Landlord / Tenant | Returns user's tenancy-anchored rooms with property title, lease status, last message preview, and unread count. |
| `POST /api/v1/chat/rooms` | Landlord / Tenant | Gets or creates room for `(property_id, landlord_id, tenant_id)` (blocks self-chat). |
| `GET /api/v1/chat/rooms/{id}/messages` | Participant | Paginated messages + signed URLs for private attachments. |
| `POST /api/v1/chat/rooms/{id}/messages` | Participant | Inserts text or tagged private attachment (`payment_proof`, `utility_bill`, `repair_photo`, `document`) → triggers **Supabase Realtime `INSERT`** broadcast to frontend. |
| `GET /api/v1/chat/rooms/{id}/search?q=` | Participant | Full-text search via PostgreSQL GIN index (`plainto_tsquery`). |
| `POST /api/v1/chat/rooms/{id}/export-evidence` | Participant | `ReportLab` compiles a **Chronological Tenancy & Dispute Evidence PDF** (Lease summary, Compliance checklist status, Rent Payment ledger, Maintenance log, and Timestamped Chat history) saved to `vault_documents`. |

#### Escalated Disputes & Lean 3-Screen Admin Console (`routers/disputes.py`, `routers/admin.py`)
| Endpoint | Auth | Behavior |
|---|---|---|
| `POST /api/v1/disputes` | Landlord / Tenant | Creates `disputes` ticket linked to active lease + auto-generates/attaches M9 `evidence_pdf_path`. |
| `GET /api/v1/disputes/mine` | Landlord / Tenant | Lists user's open/resolved disputes. |
| `GET /api/v1/admin/disputes` & `PATCH /api/v1/admin/disputes/{id}` | **Admin Only** | Lists escalated disputes, returns signed URL for `evidence_pdf_path`, records `status` (`under_mediation`/`resolved`/`dismissed`) + `resolution_notes`. |
| `GET /api/v1/admin/users` & `PATCH /api/v1/admin/users/{id}/status` | **Admin Only** | Lists users; suspends/reinstates fraudulent accounts (`account_status`, `suspension_reason`). |
| `PATCH /api/v1/admin/properties/{id}/delist` | **Admin Only** | Delists fraudulent/reported listings. |
| `POST/PATCH/DELETE /api/v1/admin/vendors` | **Admin Only** | Manages verified local Pakistani technicians (`vendors`). |
| `POST/PATCH/DELETE /api/v1/admin/laws` | **Admin Only** | Adds/updates `rental_law_provisions` and **automatically calls Modal `/embed`** to keep `pgvector` live! |

#### Frontend Routes
* `/landlord/chat` & `/tenant/chat`: Realtime split view (`supabase.channel('room:' + roomId).on('postgres_changes', ...)`) rendering clickable `payment_card`, `maintenance_card`, and `notice_card` items + full-text search + **"Export Evidence PDF"** + **"Escalate to Admin Mediation"**.
* **Admin Console (3 Clean Screens):** `/admin/disputes`, `/admin/moderation`, `/admin/catalog`.

#### Milestone M7 Gate
- [ ] Messages and inline Payment/Maintenance cards appear live across 2 browser windows without refresh.
- [ ] Full-text search locates historical chat messages; Evidence PDF exports cleanly.
- [ ] Tenant escalates a Security Deposit disagreement → Admin opens `/admin/disputes`, inspects the attached Evidence PDF, and marks it resolved; Admin adding a new vendor makes it immediately available in M8.

---

### Phase 8 — Milestone M8: All-Vercel Free Cloud Deployment, QA & Viva Polish

> **Deployment Architecture:** Both **Next.js 15 Frontend** and **FastAPI Backend** deploy to **Vercel Hobby (Fluid Compute — 2 GB RAM, 300s max duration, zero 15-minute sleep delays)** as two isolated Vercel projects from the same GitHub monorepo, alongside **Modal.com** (2-Stage Legal ML), **Supabase** (Postgres + pgvector + Auth + Private Storage + Realtime), and **Cloudinary** (Public Listing Photos).

#### Part 8A — Vercel Serverless Readiness Adjustments (Pre-Deployment Code Changes)
1. **Split Production vs. Dev Python Dependencies (`backend/`):**
   - Remove `pytest` and `pytest-asyncio` from `backend/requirements.txt` and move them into a new `backend/requirements-dev.txt` (which includes `-r requirements.txt`) so test packages are never bundled into the Vercel Python function.
   - Keep production bundle comfortably under Vercel's **500 MB** Python limit (`opencv-python-headless` + `pymupdf` + `numpy` + `reportlab` + `google-genai` ≈ ~330–380 MB).
2. **Add Vercel Backend Configuration (`backend/vercel.json` & `backend/.vercelignore`):**
   - Configure Vercel's native FastAPI ASGI entrypoint (`app` exported in `backend/app/main.py`) with Fluid Compute `maxDuration: 300` (5 minutes — ample headroom for Modal cold starts + Gemini Vision OCR / multi-clause Lease Audits) and bundle exclusions:
     ```json
     {
       "$schema": "https://openapi.vercel.sh/vercel.json",
       "functions": {
         "app/main.py": {
           "maxDuration": 300,
           "excludeFiles": "{tests/**,.venv/**,.pytest_cache/**,**/*.md,requirements-dev.txt}"
         }
       }
     }
     ```
   - Add `backend/.vercelignore` excluding `.venv/`, `tests/`, `.pytest_cache/`, `__pycache__/`, `.env`, and `*.pyc`.
   - *Safety Fallback:* If Linux wheels in Vercel's build log approach 500 MB, set `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` in the Backend Vercel project's Environment Variables (raises Python Fluid Compute bundle cap to **5 GB**).
3. **Replace Serverless-Unreliable `BackgroundTasks` on Signed Lease Upload:**
   - **Why:** On Vercel Serverless, post-response in-memory FastAPI `BackgroundTasks` (`lease_service.py` → `trigger_lease_ai_ingestion_hook`) can be frozen/terminated immediately after the HTTP response returns.
   - **Backend Adjustment (`backend/app/services/lease_service.py` & `backend/app/routers/leases.py`):** Support a query/flag or clean non-blocking behavior where `POST /api/v1/leases/{id}/upload-signed` completes atomic lease activation (uploads signed PDF, activates lease, marks property `occupied`, creates `N` rent schedule rows) without depending on post-response background execution in production (`ENV=production` skips `BackgroundTasks` and returns `ai_ingestion_queued=False` so the client drives ingestion explicitly; local tests remain green).
   - **Frontend Adjustment (`frontend/src/components/leases/`):** Immediately after `upload-signed` succeeds, automatically invoke `POST /api/v1/leases/{id}/ai/ingest` and display a clear inline *"Indexing lease clauses for Smart Lease AI..."* status banner with a manual **"Retry AI Indexing"** button if Modal/Gemini is still waking up.
4. **Enforce & Optimize for Vercel Hobby's 4.5 MB Request Body Limit:**
   - **Why:** Vercel Hobby Functions reject any inbound HTTP request body `> 4.5 MB` with `413 FUNCTION_PAYLOAD_TOO_LARGE` (Vercel's 20 MiB beta requires 4 GB RAM, which is Pro-only).
   - **Client-Side Upload Guard & Image Compression (`frontend/src/lib/fileUpload.ts`):**
     - Add `compressImageForUpload(file, { maxDimension: 1600, quality: 0.85 })` using HTML Canvas to compress large phone photos (6–12 MB) down to ~250–600 KB while preserving crispness well above OpenCV's `500×300` resolution & Laplacian blur (`>= 80.0`) thresholds.
     - Apply compression automatically before uploading CNIC/income proof images, move-in/move-out meter photos, payment proof images, maintenance ticket photos, and chat image attachments.
     - Enforce a pre-upload payload guard (`MAX_DIRECT_UPLOAD_BYTES = 4 * 1024 * 1024` — `4 MB` total per multipart request, leaving safe multipart boundary headroom below Vercel's 4.5 MB limit) across PDF uploads (signed leases, vault docs, compliance proofs) and multi-photo forms, surfacing a clear validation error before sending.
   - **Parameterized Tests:** Add `frontend/src/__tests__/fileUpload.test.ts` (`Vitest` + `it.each`) verifying single-file and multi-file size validation boundaries and MIME-type bypass rules (PDFs passed through untouched, images compressed).

#### Part 8B — Step-by-Step Free Cloud Deployment Checklist
1. **Modal.com (2-Stage Legal ML Microservice):**
   - Run `modal deploy modal_ml/app.py` and verify via `python modal_ml/verify_deployment.py` that both `/embed` and `/rerank` respond `200 OK` with `X-Modal-Secret`.
   - Confirm `rental_law_provisions` is fully seeded in Supabase `pgvector` via `database/seeds/004_seed_law_embeddings.py`.
2. **Vercel Project 1 — FastAPI Backend (`rentillect-api`):**
   - Import the GitHub repository in Vercel → set **Root Directory** to `backend` → confirm **Fluid Compute** is enabled (default on Vercel Hobby, giving **2 GB RAM / 1 vCPU** and **300s maxDuration**).
   - Configure **Production Environment Variables** matching [backend/app/config.py](file:///d:/Rentillect_fyp/backend/app/config.py):
     - `ENV=production`
     - `CORS_ORIGINS=https://<frontend-domain>.vercel.app` *(update once Project 2 URL is assigned)*
     - `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
     - `GEMINI_API_KEY`, `GEMINI_OCR_API_KEY` *(optional)*, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS`
     - `MODAL_ML_URL`, `MODAL_API_SECRET`
     - `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`
     - *(Optional if bundle approaches 500 MB)* `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`
   - Deploy and verify `GET https://<backend-domain>.vercel.app/api/v1/health` returns `{"status": "ok", "db": "connected", "cities_count": 6}`.
3. **Vercel Project 2 — Next.js 15 Frontend (`rentillect-web`):**
   - Import the same GitHub repository as a second Vercel project → set **Root Directory** to `frontend` → **Framework Preset** = `Next.js`.
   - Configure **Production Environment Variables**:
     - `NEXT_PUBLIC_SUPABASE_URL`
     - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
     - `NEXT_PUBLIC_API_URL=https://<backend-domain>.vercel.app/api/v1`
     - `NEXT_PUBLIC_CLOUDINARY_CLOUD_NAME`
     - `NEXT_PUBLIC_CLOUDINARY_UPLOAD_PRESET=rentillect-listings`
     - `NEXT_PUBLIC_MAP_STYLE_URL=https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json`
   - Deploy and confirm the live production URL `https://<frontend-domain>.vercel.app` loads cleanly.
4. **Cross-Service CORS, Auth & Storage Wiring:**
   - Update `CORS_ORIGINS` on **Vercel Project 1 (`rentillect-api`)** to the exact live `https://<frontend-domain>.vercel.app` URL (no trailing slash) and trigger a redeploy.
   - In **Supabase Dashboard → Authentication → URL Configuration**, set **Site URL** to `https://<frontend-domain>.vercel.app` and add `https://<frontend-domain>.vercel.app/**` to **Redirect URLs**.
   - Verify Supabase Realtime replication is active on `chat_messages` and all 4 private storage buckets (`verification-docs`, `leases`, `vault`, `chat-attachments`) enforce RLS policies.

#### Part 8C — UI/UX Polish, 1-Click Demo Login & Showcase Seeding
1. **Frontend Polish, Resilience & Mobile Audit:**
   - Polish Landing Page (`frontend/src/app/page.tsx`) with clear Pakistani rental lifecycle overview, live property search CTA, and role-aware entry links.
   - Add graceful error boundaries (`frontend/src/app/error.tsx`, `frontend/src/app/not-found.tsx`, `frontend/src/app/(dashboard)/error.tsx`) and loading skeletons (`loading.tsx`) across public discovery and dashboard routes.
   - Audit empty states and mobile responsiveness (`375px` to `1440px`) across `AppShell`/Sidebar, Property Creation Wizard, MapLibre split view, Lease Workspace tabs, Realtime Chat split view, and the 3-screen Admin Console.
   - Confirm `npm test` (Vitest) and `npm run build` succeed with zero TypeScript or build warnings.
2. **1-Click "Try Live Demo" Login Panel (`frontend/src/app/(public)/login/page.tsx`):**
   - Below the standard email/password form, add a compact **"Explore Live Demo"** card with 1-click sign-in buttons for **Demo Landlord**, **Demo Tenant**, and **Demo Dual-Role** (so examiners and evaluators can immediately inspect the entire lifecycle without manually completing signup/onboarding).
   - **Security Guardrail:** **Never** expose a public 1-click button or hardcoded credentials for **Admin** on `/login` — keep Admin manual-login only so public visitors cannot suspend demo accounts or mutate master laws/vendors.
3. **Demo Personas, Showcase Tenancy & 50 Listings Seed (`database/seeds/003_demo_accounts_and_listings.py`):**
   - Author an idempotent Python seed script (with a `--reset` CLI flag to cleanly wipe and re-seed demo records in seconds before the viva) using the Supabase Admin Auth API + service-role client:
     - **4 Distinct Demo Accounts** (complete Pakistani profiles with valid 13-digit CNICs, `+92` mobile numbers, addresses, and PK IBANs):
       1. **Demo Landlord** (`landlord@demo.rentillect.pk`) — Pure landlord view owning listings across Islamabad & Rawalpindi Cantt + active showcase tenancy + 1 pending applicant ready to inspect in the Screening & CNIC Verification drawer.
       2. **Demo Tenant** (`tenant@demo.rentillect.pk`) — Pure tenant view linked to the active showcase tenancy so visitors can immediately test Smart Lease AI Q&A/Audit, view rent receipts, file maintenance complaints, chat live, or apply to any of the other 49 listings.
       3. **Demo Dual-Role** (`dual@demo.rentillect.pk`) — Both `landlord` & `tenant` roles enabled to showcase the `Landlord ⇄ Tenant` role switcher and self-dealing guard without cluttering single-role demo views.
       4. **Admin** (preserved/verified alongside `000_seed_admin.py`) — Pre-seeded with 1 sample escalated dispute (with attached Evidence PDF) so `/admin/disputes` is immediately demonstrable.
     - **1 Pre-Populated Showcase Active Tenancy** (between Demo Landlord & Demo Tenant):
       - Active 11-month lease with signed PDF, partially completed jurisdiction compliance checklist, rent ledger (paid + upcoming rows + generated receipt), sample maintenance ticket, sample Realtime chat thread, and **pre-indexed `lease_clauses` + embeddings** so Smart Lease AI Q&A and Audit work on the very first click.
     - **50 Realistic Pakistani Listings** covering **all 45 seeded areas** across all 6 cities & 6 legal jurisdictions (`islamabad`, `punjab`, `sindh`, `kpk`, `balochistan`, `cantonment`), with at least 1 listing in every seeded area plus 5 extra listings in high-traffic sectors (e.g., Islamabad F-7/E-11, Rawalpindi Cantt, Lahore DHA, Karachi Clifton Cantt), authentic Marla/Kanal/Sq.Yd specs, separate/shared utility meters, realistic PKR rents, accurate sector coordinates, and a curated set of ~15–20 Cloudinary-hosted property photos mapped cleanly by property type.

#### Part 8D — Final 12-Step E2E Viva Acceptance Test (On Live Vercel Stack)
1. Dual-role signup & role switcher (`Landlord ⇄ Tenant`) + self-dealing rejection.
2. List Upper Portion in **Rawalpindi Cantt** → verify `cantonment` tag + MapLibre GL pin.
3. Public filter & MapLibre GL discovery → Tenant applies with 2 guarantors.
4. Upload blurry CNIC → OpenCV rejects; upload clean Smart CNIC (auto-compressed `< 4 MB` client-side) → Gemini Vision + RapidFuzz verifies & boosts Fit Score.
5. Landlord accepts → 1-click **11-Month *Kiraya Nama* PDF** pre-filled with CNICs, IBAN, witnesses & Cantonments Act.
6. Verify jurisdiction checklist adapts (Cantonment vs. Punjab PRPA Sec. 5/9 vs. Sindh 48-hr TRUST).
7. Upload photographed stamp-paper lease PDF (`<= 4 MB`) → frontend chains `/ai/ingest` with live indexing status → PII scrubbed → clauses embedded via Modal → **Lease vs. Law Audit** flags planted violations with exact Act & Section citations.
8. Ask Roman Urdu question in Lease Q&A → grounded response with clause citation + Semantic Clause Highlight.
9. Record Move-In Electricity/Gas meter readings → Tenant uploads IBFT rent slip → Landlord verifies → **Official Rent Receipt PDF** downloads.
10. Tenant reports *"roof seepage"* → Maintenance Agent reads M6 lease + law, assigns **Landlord** responsibility, matches local sector technician, Landlord approves.
11. Tenant triggers Move-Out Settlement → Security Deposit calculator auto-deducts tenant-liable repair & exports Settlement PDF.
12. Escalate dispute with M9 **Evidence PDF** → Admin logs in at `/login` → resolves mediation in `/admin/disputes`.

#### Part 8E — Post-Launch Audit Hardening & Map Optimization (Completed)
1. **RLS & File Upload Security Hardening:**
   - Added [database/migrations/003_harden_rls_policies.sql](file:///d:/Rentillect_fyp/database/migrations/003_harden_rls_policies.sql) tightening row-level security policies across tenancy, vault, chat, and dispute tables.
   - Added [backend/app/services/file_validation.py](file:///d:/Rentillect_fyp/backend/app/services/file_validation.py) enforcing server-side magic-byte and MIME validation on all PDF and image uploads.
   - Added comprehensive regression suites: [backend/tests/test_audit_regressions.py](file:///d:/Rentillect_fyp/backend/tests/test_audit_regressions.py) and [frontend/src/__tests__/audit_regressions.test.ts](file:///d:/Rentillect_fyp/frontend/src/__tests__/audit_regressions.test.ts).
2. **WebGL Clustered Discovery Map:**
   - Added `GET /api/v1/properties/map-pins` and [frontend/src/lib/mapGeoJson.ts](file:///d:/Rentillect_fyp/frontend/src/lib/mapGeoJson.ts) to render WebGL-clustered property dots cleanly in `PropertiesMapView.tsx` (fixing top-left pin overlap and improving performance across 50+ listings).
3. **Production Deployment & Collaboration Readiness:**
   - Live Frontend: `https://rentillect-web.vercel.app` • Live Backend API: `https://rentillect-api.vercel.app` • Modal ML: `rentillect-ml-api`.
   - Tracked `frontend/.env.local.example` and `backend/.env.example` cleanly in Git while keeping real secrets and local `.vercel/` metadata gitignored.
   - Added root [README.md](file:///d:/Rentillect_fyp/README.md) and [Project_Description_and_Modules.md](file:///d:/Rentillect_fyp/Project_Description_and_Modules.md).

#### Milestone M8 Gate
- [x] All backend `pytest` suites and frontend `Vitest` suites (including `fileUpload.test.ts` and `audit_regressions`) pass with zero failures; `next build` succeeds cleanly.
- [x] Both Vercel projects (`rentillect-api` + `rentillect-web`) and Modal ML (T4 GPU) are live over HTTPS with verified health check, CORS, Supabase Auth redirects, and Realtime chat across 2 live browser sessions.
- [x] `003_demo_accounts_and_listings.py` seeds all 4 demo accounts, the pre-populated showcase tenancy (including pre-indexed AI clauses & sample dispute), and **50 listings across all 45 seeded areas** cleanly; `--reset` restores the showcase state idempotently.
- [x] `/login` 1-click demo buttons sign into Demo Landlord, Demo Tenant, and Demo Dual-Role cleanly while keeping Admin manual-login only.
- [x] All 12 E2E Viva Acceptance Test steps pass on the live Vercel production URL with zero `413`, `502`, or CORS errors.

---

## 6. Phase Dependency Map

```mermaid
flowchart TD
    P0["Phase 0 (M0)\nSetup, 23-Table Schema & Seeds"] --> P1["Phase 1 (M1)\nDual-Role Auth, Admin & Shell"]
    P1 --> P2["Phase 2 (M2)\nPakistani Properties & MapLibre GL"]
    P2 --> P3["Phase 3 (M3)\nApplicant Fit Score & OpenCV/Gemini CNIC"]
    P3 --> P4["Phase 4 (M4)\n11-Month Kiraya Nama & Dynamic Compliance"]
    P4 --> P5["Phase 5 (M5)\nColab 2-Stage ML, Modal & Smart Lease AI"]
    P5 --> P6["Phase 6 (M6)\nRent Ledger, Settlement & Maintenance Agent"]
    P6 --> P7["Phase 7 (M7)\nRealtime Chat, Evidence PDF & Admin Desk"]
    P7 --> P8["Phase 8 (M8)\nAll-Vercel + Modal Deploy & Viva QA"]
```
