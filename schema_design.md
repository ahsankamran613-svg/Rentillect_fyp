# Rentillect — Database Schema Design

> **Stack:** Supabase (PostgreSQL 15+ + `pgvector` + Auth + Private Storage + Realtime)  
> **Maps:** MapLibre GL JS (`DOUBLE PRECISION` WGS84 coordinates + City/Area camera centers)  
> **Vector Embeddings:** `vector(768)` (Fine-tuned `intfloat/multilingual-e5-base` hosted on Modal.com)  
> **Scope:** 9 Interconnected Pakistani Rental Lifecycle Modules • 3 Roles (`landlord`, `tenant`, `admin` — Lean Governance & Mediation) • Zero Bloat

---

## 1. Design Principles

1. **Zero Orphan Tables:** Every table belongs to one of the 9 connected modules and links cleanly along the tenancy lifecycle (`profiles` → `properties` → `applications` → `tenant_verifications` → `leases` → `rent_payments` / `maintenance_tickets` / `chat_rooms`).
2. **Jurisdiction-First Architecture:** `areas` and `properties` store an explicit `legal_jurisdiction` enum (`punjab`, `sindh`, `islamabad`, `kpk`, `balochistan`, `cantonment`) so **Cantonment areas** (e.g., Rawalpindi Cantt, Lahore Cantt, Clifton Cantt) are never misrouted to provincial rent acts.
3. **Privacy-By-Design:**
   - Public property photos live on **Cloudinary**.
   - Sensitive documents (CNICs, signed *Kiraya Namas*, IBFT slips, Police Verification receipts) live in **private Supabase Storage buckets** referenced by `storage_path` and served only via short-lived signed URLs.
   - `lease_clauses` stores **PII-scrubbed text** (`anonymized_text`) before embedding or LLM calls.
4. **Dynamic Compliance Over Hardcoded Booleans:** `compliance_checklists` uses one row per statutory step so Punjab, Sindh, Islamabad, KP, Balochistan, and Cantonment tenancies automatically get their exact legal checklists and deadlines.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    profiles ||--o{ user_roles : "has"
    profiles ||--o{ properties : "owns"
    cities ||--o{ areas : "contains"
    cities ||--o{ properties : "locates"
    areas ||--o{ properties : "assigns_jurisdiction"
    properties ||--o{ property_images : "displays"
    properties ||--o{ applications : "receives"
    profiles ||--o{ applications : "submits"
    applications ||--o{ tenant_verifications : "verifies"
    properties ||--o{ leases : "governs"
    applications ||--o| leases : "converts_to"
    leases ||--o{ compliance_checklists : "tracks"
    leases ||--o{ vault_documents : "stores"
    leases ||--o{ lease_clauses : "embeds"
    leases ||--o{ lease_ai_analyses : "audits"
    leases ||--o{ lease_qa_messages : "answers"
    leases ||--o{ rent_payments : "schedules"
    leases ||--o{ utility_handovers : "records_meters"
    leases ||--o| security_settlements : "settles"
    leases ||--o{ maintenance_tickets : "logs"
    leases ||--o{ disputes : "escalates"
    vendors ||--o{ maintenance_tickets : "assigned_to"
    properties ||--o{ chat_rooms : "anchors"
    leases ||--o{ chat_rooms : "links"
    chat_rooms ||--o{ chat_messages : "contains"
```

---

## 3. Complete PostgreSQL + `pgvector` Schema (Ready for Migration `001_initial_schema.sql`)

```sql
-- ============================================================================
-- EXTENSIONS
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ============================================================================
-- CUSTOM ENUMS
-- ============================================================================

-- Roles (Landlord, Tenant, and Lean Platform Admin for trust, disputes & master data)
CREATE TYPE user_role AS ENUM ('landlord', 'tenant', 'admin');
CREATE TYPE account_status AS ENUM ('active', 'suspended');

-- Legal Jurisdictions (6 local regimes + 'federal' for nationwide statutes in RAG)
CREATE TYPE legal_jurisdiction AS ENUM (
    'punjab',
    'sindh',
    'islamabad',
    'kpk',
    'balochistan',
    'cantonment',
    'federal'
);

-- Pakistani Property Taxonomy
CREATE TYPE property_type AS ENUM (
    'upper_portion',
    'lower_portion',
    'full_house',
    'apartment',
    'annex',
    'hostel_room',
    'commercial'
);

CREATE TYPE property_status AS ENUM ('draft', 'active', 'occupied', 'delisted');
CREATE TYPE area_unit AS ENUM ('marla', 'kanal', 'sq_yards', 'sq_ft');
CREATE TYPE occupancy_preference AS ENUM ('any', 'family_only', 'bachelors_only', 'female_only');
CREATE TYPE meter_type AS ENUM ('separate', 'shared', 'lpg_cylinder', 'none');

-- Screening & Verification
CREATE TYPE occupancy_type AS ENUM ('family', 'bachelors', 'students', 'individual');
CREATE TYPE income_source AS ENUM ('salaried', 'business', 'freelancer', 'student_sponsored');
CREATE TYPE application_status AS ENUM (
    'submitted',
    'verifying_docs',
    'shortlisted',
    'accepted',
    'rejected',
    'withdrawn'
);
CREATE TYPE verification_doc_type AS ENUM ('cnic_front', 'cnic_back', 'income_proof');
CREATE TYPE verification_status AS ENUM ('pending', 'verified', 'flagged', 'rejected');

-- Lease, Vault & Law RAG
CREATE TYPE lease_status AS ENUM (
    'draft',
    'pending_signatures',
    'active',
    'renewed',
    'expired',
    'terminated'
);

CREATE TYPE vault_doc_category AS ENUM (
    'kiraya_nama_draft',
    'signed_estamp_lease',
    'police_verification_receipt',
    'notice_to_vacate',
    'renewal_notice',
    'security_settlement_statement',
    'rent_receipt',
    'utility_handover_photo',
    'cnic_copy',
    'other'
);

CREATE TYPE law_category AS ENUM (
    'rent_increase',
    'eviction',
    'security_deposit',
    'maintenance',
    'utilities',
    'registration_stamp',
    'police_verification',
    'rent_receipts',
    'subletting',
    'dispute_resolution'
);

-- Rent Ledger & Payments
CREATE TYPE payment_status AS ENUM (
    'unpaid',
    'pending_verification',
    'paid',
    'overdue',
    'waived'
);
CREATE TYPE payment_method AS ENUM (
    'ibft',
    'raast',
    'easypaisa_jazzcash',
    'crossed_cheque',
    'cash'
);

-- Autonomous Maintenance Agent
CREATE TYPE maintenance_category AS ENUM (
    'plumbing',
    'electrical',
    'hvac_ac',
    'structural_seepage',
    'gas_geyser',
    'carpentry',
    'general'
);
CREATE TYPE urgency_level AS ENUM ('low', 'medium', 'high', 'emergency');
CREATE TYPE repair_responsibility AS ENUM ('landlord', 'tenant', 'shared');
CREATE TYPE ticket_status AS ENUM (
    'triaging',
    'awaiting_approval',
    'approved',
    'in_progress',
    'completed',
    'rejected'
);

-- Context-Aware Chat & Escalated Disputes
CREATE TYPE chat_message_type AS ENUM (
    'text',
    'payment_card',
    'maintenance_card',
    'notice_card',
    'system_event'
);

CREATE TYPE dispute_category AS ENUM (
    'security_deposit',
    'rent_payment',
    'maintenance_liability',
    'illegal_eviction_or_utility_cut',
    'fraudulent_listing_or_id',
    'other'
);
CREATE TYPE dispute_status AS ENUM ('open', 'under_mediation', 'resolved', 'dismissed');

-- ============================================================================
-- MODULE 1: IDENTITY & DUAL-ROLE ONBOARDING
-- ============================================================================

CREATE TABLE profiles (
    id                      UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name               VARCHAR(150) NOT NULL,
    father_or_husband_name  VARCHAR(150),                 -- Required for Pakistani Kiraya Nama & CNIC match
    phone                   VARCHAR(20),                  -- +92 3XX XXXXXXX
    cnic                    VARCHAR(15) UNIQUE,           -- 13-digit XXXXX-XXXXXXX-X
    permanent_address       TEXT,                         -- Required for Kiraya Nama & Police Registration
    avatar_url              TEXT,
    bank_name               VARCHAR(100),                 -- Optional landlord payout bank (PRPA Sec. 6)
    iban                    VARCHAR(34),                  -- PKXX XXXX XXXX XXXX XXXX XXXX
    account_status          account_status NOT NULL DEFAULT 'active',
    suspension_reason       TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE user_roles (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    role        user_role NOT NULL,
    granted_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, role)
);

-- ============================================================================
-- MODULE 2: PAKISTANI PROPERTY & JURISDICTION MANAGER
-- ============================================================================

CREATE TABLE cities (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE,             -- e.g., Islamabad, Rawalpindi, Lahore, Karachi
    province    VARCHAR(50) NOT NULL,                     -- Punjab, Sindh, ICT, KPK, Balochistan
    center_lat  DOUBLE PRECISION NOT NULL,                -- MapLibre GL camera center
    center_lng  DOUBLE PRECISION NOT NULL
);

CREATE TABLE areas (
    id            SERIAL PRIMARY KEY,
    city_id       INT NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
    name          VARCHAR(120) NOT NULL,                  -- e.g., E-11, F-10, Rawalpindi Cantt, DHA Phase 5
    jurisdiction  legal_jurisdiction NOT NULL,            -- Auto-routes Cantt areas to 'cantonment'!
    center_lat    DOUBLE PRECISION,
    center_lng    DOUBLE PRECISION,
    UNIQUE (city_id, name)
);

CREATE TABLE properties (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id                 UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title                    VARCHAR(200) NOT NULL,
    description              TEXT,
    property_type            property_type NOT NULL,
    status                   property_status NOT NULL DEFAULT 'draft',

    -- Location & Legal Jurisdiction (MapLibre GL)
    city_id                  INT NOT NULL REFERENCES cities(id),
    area_id                  INT NOT NULL REFERENCES areas(id),
    jurisdiction             legal_jurisdiction NOT NULL, -- Snapshot from areas.jurisdiction for fast RAG filter
    street_address           TEXT,
    latitude                 DOUBLE PRECISION,
    longitude                DOUBLE PRECISION,

    -- Pakistani Size & Financial Terms
    area_size                NUMERIC(8, 2) NOT NULL,
    area_unit                area_unit NOT NULL DEFAULT 'marla',
    rent_amount              NUMERIC(12, 2) NOT NULL CHECK (rent_amount > 0),
    security_deposit_months  SMALLINT NOT NULL DEFAULT 2 CHECK (security_deposit_months BETWEEN 0 AND 12),
    advance_rent_months      SMALLINT NOT NULL DEFAULT 1 CHECK (advance_rent_months BETWEEN 0 AND 12),
    society_maintenance_fee  NUMERIC(10, 2) NOT NULL DEFAULT 0,

    -- Pakistani Living Specs & Utilities
    bedrooms                 SMALLINT NOT NULL DEFAULT 1,
    bathrooms                SMALLINT NOT NULL DEFAULT 1,
    is_furnished             BOOLEAN NOT NULL DEFAULT FALSE,
    occupancy_preference     occupancy_preference NOT NULL DEFAULT 'any',
    electricity_meter        meter_type NOT NULL DEFAULT 'separate',
    gas_meter                meter_type NOT NULL DEFAULT 'separate',
    amenities                TEXT[] NOT NULL DEFAULT '{}', -- e.g., {'ups_solar','sweet_water','parking','servant_quarter'}
    available_from           DATE,

    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE property_images (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id           UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    cloudinary_url        TEXT NOT NULL,
    cloudinary_public_id  VARCHAR(255) NOT NULL,
    is_cover              BOOLEAN NOT NULL DEFAULT FALSE,
    display_order         SMALLINT NOT NULL DEFAULT 0,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MODULE 3: SMART APPLICANT SCREENING ENGINE
-- ============================================================================

CREATE TABLE applications (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id              UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    applicant_id             UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    status                   application_status NOT NULL DEFAULT 'submitted',

    -- Pakistani Applicant Profile
    occupancy_type           occupancy_type NOT NULL DEFAULT 'family',
    household_size           SMALLINT NOT NULL DEFAULT 1 CHECK (household_size >= 1),
    income_source            income_source NOT NULL,
    occupation               VARCHAR(150),
    employer_or_institution  VARCHAR(150),                -- Employer, Business Name, or University
    monthly_income           NUMERIC(12, 2) NOT NULL CHECK (monthly_income >= 0),
    move_in_date             DATE NOT NULL,
    intended_months          SMALLINT NOT NULL DEFAULT 11,

    -- 2 Guarantors / References (reused for Kiraya Nama Witnesses & Police Verification)
    -- Format: [{"name":"...","cnic":"XXXXX-XXXXXXX-X","phone":"+92...","relation":"..."}]
    guarantors               JSONB NOT NULL DEFAULT '[]'::jsonb,
    additional_notes         TEXT,

    -- Multi-Factor Fit Score (0–100)
    match_score              SMALLINT CHECK (match_score BETWEEN 0 AND 100),
    score_breakdown          JSONB DEFAULT '{}'::jsonb,   -- {affordability, occupancy_fit, refs_proof, verification}
    review_notes             TEXT,

    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MODULE 4: AI CNIC & DOCUMENT VERIFICATION PIPELINE
-- ============================================================================

CREATE TABLE tenant_verifications (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id         UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    tenant_id              UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    document_type          verification_doc_type NOT NULL,
    storage_path           TEXT NOT NULL,                 -- Private bucket: verification-docs/{tenant_id}/...

    -- FE 1: OpenCV Quality Gate
    quality_passed         BOOLEAN NOT NULL DEFAULT FALSE,
    blur_score             DOUBLE PRECISION,              -- Laplacian variance
    glare_score            DOUBLE PRECISION,              -- Overexposed pixel ratio
    quality_issues         TEXT[] NOT NULL DEFAULT '{}',

    -- FE 2: Hybrid OCR Extraction (Modal EasyOCR + Gemini Vision fallback)
    ocr_engine             VARCHAR(40),                   -- 'easyocr_modal' | 'gemini_vision_fallback'
    extracted_data         JSONB DEFAULT '{}'::jsonb,     -- {full_name, father_name, cnic, dob, expiry_date, address}
    is_cnic_expired        BOOLEAN NOT NULL DEFAULT FALSE,
    extraction_confidence  NUMERIC(4, 3),

    -- FE 3: RapidFuzz Cross-Reference & Verdict
    cross_ref_scores       JSONB DEFAULT '{}'::jsonb,     -- {name_ratio, cnic_exact, father_name_ratio, overall}
    status                 verification_status NOT NULL DEFAULT 'pending',
    reviewed_by            UUID REFERENCES profiles(id),
    review_notes           TEXT,

    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (application_id, document_type)
);

-- ============================================================================
-- MODULE 5: 11-MONTH LEASE & LEGAL COMPLIANCE VAULT
-- ============================================================================

CREATE TABLE leases (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id           UUID NOT NULL REFERENCES properties(id),
    application_id        UUID UNIQUE REFERENCES applications(id),
    landlord_id           UUID NOT NULL REFERENCES profiles(id),
    tenant_id             UUID NOT NULL REFERENCES profiles(id),
    parent_lease_id       UUID REFERENCES leases(id),     -- Links 11-month renewals cleanly
    jurisdiction          legal_jurisdiction NOT NULL,    -- Snapshot from property for legal immutability
    status                lease_status NOT NULL DEFAULT 'draft',

    -- 11-Month Pakistani Terms
    start_date            DATE NOT NULL,
    end_date              DATE NOT NULL,
    monthly_rent          NUMERIC(12, 2) NOT NULL CHECK (monthly_rent > 0),
    security_deposit      NUMERIC(12, 2) NOT NULL CHECK (security_deposit >= 0),
    advance_rent          NUMERIC(12, 2) NOT NULL DEFAULT 0,
    annual_increment_pct  NUMERIC(4, 2) NOT NULL DEFAULT 10.00,
    payment_due_day       SMALLINT NOT NULL DEFAULT 5 CHECK (payment_due_day BETWEEN 1 AND 28),
    notice_period_days    SMALLINT NOT NULL DEFAULT 30,

    -- PDF Storage Paths (Private bucket: leases)
    draft_pdf_path        TEXT,
    signed_pdf_path       TEXT,
    signed_at             TIMESTAMPTZ,

    -- Termination
    terminated_by         UUID REFERENCES profiles(id),
    termination_reason    TEXT,

    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (end_date > start_date),
    CHECK (landlord_id <> tenant_id)
);

CREATE TABLE vault_documents (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id      UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    uploaded_by   UUID NOT NULL REFERENCES profiles(id),
    category      vault_doc_category NOT NULL,
    title         VARCHAR(200) NOT NULL,
    storage_path  TEXT NOT NULL,                          -- Private bucket: vault/{lease_id}/...
    metadata      JSONB NOT NULL DEFAULT '{}'::jsonb,     -- e.g., template inputs, notice served_at
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE compliance_checklists (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id           UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    step_key           VARCHAR(60) NOT NULL,              -- e.g., 'estamp_challan_32a', 'punjab_police_app'
    title              VARCHAR(200) NOT NULL,
    legal_reference    VARCHAR(200),                      -- e.g., 'PRPA 2009 Sec. 5 & 9 (10% Tribunal fine)'
    deadline_days      SMALLINT,                          -- e.g., 15 (Punjab), 2 (Sindh), 1 (KP), 30 (ICT)
    is_mandatory       BOOLEAN NOT NULL DEFAULT TRUE,
    is_completed       BOOLEAN NOT NULL DEFAULT FALSE,
    completed_by       UUID REFERENCES profiles(id),
    completed_at       TIMESTAMPTZ,
    proof_document_id  UUID REFERENCES vault_documents(id) ON DELETE SET NULL,
    UNIQUE (lease_id, step_key)
);

-- ============================================================================
-- MODULE 6: SMART LEASE AI & PAKISTANI LAW ENGINE
-- ============================================================================

CREATE TABLE rental_law_provisions (
    id              SERIAL PRIMARY KEY,
    jurisdiction    legal_jurisdiction NOT NULL,          -- 'punjab'|'sindh'|'islamabad'|'kpk'|'balochistan'|'cantonment'|'federal'
    statute_name    VARCHAR(200) NOT NULL,
    section_number  VARCHAR(60) NOT NULL,
    title           VARCHAR(255) NOT NULL,
    category        law_category NOT NULL,
    content         TEXT NOT NULL,
    is_precedent    BOOLEAN NOT NULL DEFAULT FALSE,       -- True for SC rulings (e.g., 2024 SCMR 1560)
    embedding       vector(768)                           -- Fine-tuned intfloat/multilingual-e5-base
);

CREATE TABLE lease_clauses (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id         UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    clause_index     SMALLINT NOT NULL,
    clause_heading   VARCHAR(200),
    page_number      SMALLINT,
    anonymized_text  TEXT NOT NULL,                       -- PII-scrubbed text (CNIC/Phone/IBAN redacted)
    embedding        vector(768),                         -- Powers Semantic Clause Highlighter & M8 Agent
    UNIQUE (lease_id, clause_index)
);

CREATE TABLE lease_ai_analyses (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id              UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    analysis_type         VARCHAR(30) NOT NULL CHECK (analysis_type IN ('three_pillar_summary', 'compliance_audit')),
    jurisdiction_applied  legal_jurisdiction NOT NULL,
    health_score          SMALLINT CHECK (health_score BETWEEN 0 AND 100),
    result_json           JSONB NOT NULL,                 -- Strict Pydantic JSON output
    model_used            VARCHAR(80) NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (lease_id, analysis_type)
);

CREATE TABLE lease_qa_messages (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id    UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    role        VARCHAR(15) NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT NOT NULL,
    citations   JSONB NOT NULL DEFAULT '[]'::jsonb,       -- [{clause_index, statute_name, section_number}]
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MODULE 7: RENT LEDGER, UTILITY HANDOVER & SECURITY SETTLEMENT
-- ============================================================================

CREATE TABLE rent_payments (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id             UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    period_month         SMALLINT NOT NULL CHECK (period_month BETWEEN 1 AND 12),
    period_year          SMALLINT NOT NULL,
    due_date             DATE NOT NULL,
    amount               NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status               payment_status NOT NULL DEFAULT 'unpaid',

    payment_method       payment_method,
    transaction_ref      VARCHAR(120),                    -- IBFT / Raast / Cheque number
    proof_slip_path      TEXT,                            -- Private bucket: vault/{lease_id}/slips/...
    receipt_document_id  UUID REFERENCES vault_documents(id) ON DELETE SET NULL, -- Generated Official Receipt PDF

    submitted_at         TIMESTAMPTZ,
    verified_by          UUID REFERENCES profiles(id),
    verified_at          TIMESTAMPTZ,
    notes                TEXT,
    UNIQUE (lease_id, period_year, period_month)
);

CREATE TABLE utility_handovers (
    id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id                   UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    handover_type              VARCHAR(15) NOT NULL CHECK (handover_type IN ('move_in', 'move_out')),
    electricity_meter_reading  NUMERIC(12, 2),
    electricity_photo_path     TEXT,
    gas_meter_reading          NUMERIC(12, 2),
    gas_photo_path             TEXT,
    pending_utility_dues       NUMERIC(10, 2) NOT NULL DEFAULT 0,
    property_condition_notes   TEXT,
    recorded_by                UUID NOT NULL REFERENCES profiles(id),
    confirmed_by               UUID REFERENCES profiles(id),
    confirmed_at               TIMESTAMPTZ,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (lease_id, handover_type)
);

CREATE TABLE security_settlements (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id               UUID NOT NULL UNIQUE REFERENCES leases(id) ON DELETE CASCADE,
    held_deposit           NUMERIC(12, 2) NOT NULL,
    unpaid_rent_deduction  NUMERIC(12, 2) NOT NULL DEFAULT 0,
    utility_dues_deduction NUMERIC(12, 2) NOT NULL DEFAULT 0,
    maintenance_deduction  NUMERIC(12, 2) NOT NULL DEFAULT 0, -- Synced from tenant-liable tickets in M8
    other_deductions       JSONB NOT NULL DEFAULT '[]'::jsonb, -- [{reason, amount}]
    net_refundable         NUMERIC(12, 2) NOT NULL,
    status                 VARCHAR(20) NOT NULL DEFAULT 'draft'
                           CHECK (status IN ('draft', 'proposed', 'accepted', 'settled')),
    settlement_pdf_id      UUID REFERENCES vault_documents(id) ON DELETE SET NULL,
    settled_at             TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MODULE 8: AUTONOMOUS MAINTENANCE & REPAIR AGENT
-- ============================================================================

CREATE TABLE vendors (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                 VARCHAR(150) NOT NULL,
    phone                VARCHAR(20) NOT NULL,
    specialty            maintenance_category NOT NULL,
    city_id              INT NOT NULL REFERENCES cities(id),
    service_areas        TEXT[] NOT NULL DEFAULT '{}',    -- e.g., {'E-11','F-10','F-11','G-11'}
    visit_fee_pkr        NUMERIC(10, 2) NOT NULL DEFAULT 1000,
    rating               NUMERIC(2, 1) NOT NULL DEFAULT 4.5 CHECK (rating BETWEEN 1.0 AND 5.0),
    is_available         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE maintenance_tickets (
    id                        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id                  UUID NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    property_id               UUID NOT NULL REFERENCES properties(id),
    reported_by               UUID NOT NULL REFERENCES profiles(id),
    description               TEXT NOT NULL,              -- English or Roman Urdu complaint
    photo_paths               TEXT[] NOT NULL DEFAULT '{}',

    -- FE 1: Lease-Aware AI Triage (Forced JSON)
    category                  maintenance_category,
    urgency                   urgency_level,
    responsibility            repair_responsibility,      -- Decided using M6 lease clauses + Pakistani law
    responsibility_reasoning  TEXT,                       -- Exact clause + statutory rationale
    estimated_cost_min        NUMERIC(10, 2),
    estimated_cost_max        NUMERIC(10, 2),

    -- FE 2: Local Sector Vendor Matching
    recommended_vendor_id     UUID REFERENCES vendors(id),
    assigned_vendor_id        UUID REFERENCES vendors(id),

    -- FE 3: Human-in-the-Loop Landlord Approval
    approval_draft            TEXT,
    status                    ticket_status NOT NULL DEFAULT 'triaging',
    approved_by               UUID REFERENCES profiles(id),
    approved_at               TIMESTAMPTZ,
    actual_cost               NUMERIC(10, 2),
    deduct_from_security      BOOLEAN NOT NULL DEFAULT FALSE, -- Flows into M7 security_settlements

    created_at                TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MODULE 9: CONTEXT-AWARE CHAT & DISPUTE EVIDENCE HUB
-- ============================================================================

CREATE TABLE chat_rooms (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id      UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    lease_id         UUID REFERENCES leases(id) ON DELETE SET NULL, -- Linked once lease is created
    landlord_id      UUID NOT NULL REFERENCES profiles(id),
    tenant_id        UUID NOT NULL REFERENCES profiles(id),
    last_message_at  TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (property_id, landlord_id, tenant_id),
    CHECK (landlord_id <> tenant_id)
);

CREATE TABLE chat_messages (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id          UUID NOT NULL REFERENCES chat_rooms(id) ON DELETE CASCADE,
    sender_id        UUID NOT NULL REFERENCES profiles(id),
    message_type     chat_message_type NOT NULL DEFAULT 'text',
    content          TEXT,
    action_payload   JSONB,                               -- Inline cards: {payment_id}|{ticket_id}|{doc_id}
    attachment_path  TEXT,                                -- Private bucket: chat-attachments/{room_id}/...
    attachment_tag   VARCHAR(30),                         -- 'payment_proof'|'utility_bill'|'repair_photo'|'document'
    is_read          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- PLATFORM GOVERNANCE & DISPUTE MEDIATION (ADMIN ROLE — LEAN)
-- ============================================================================

CREATE TABLE disputes (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lease_id                UUID REFERENCES leases(id) ON DELETE SET NULL,
    property_id             UUID REFERENCES properties(id) ON DELETE SET NULL,
    raised_by               UUID NOT NULL REFERENCES profiles(id),
    against_user_id         UUID NOT NULL REFERENCES profiles(id),
    category                dispute_category NOT NULL,
    description             TEXT NOT NULL,
    evidence_pdf_path       TEXT,                         -- Auto-linked M9 Dispute Evidence PDF snapshot
    status                  dispute_status NOT NULL DEFAULT 'open',
    assigned_admin_id       UUID REFERENCES profiles(id),
    resolution_notes        TEXT,
    resolved_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

## 4. Indexes, Constraints & Vector Search RPC

```sql
-- 1. Business Integrity Partial Unique Indexes
-- Only ONE active lease allowed per property at a time
CREATE UNIQUE INDEX idx_one_active_lease_per_property
    ON leases (property_id) WHERE status = 'active';

-- Prevent duplicate in-progress applications by the same tenant on the same property
CREATE UNIQUE INDEX idx_one_open_app_per_tenant_property
    ON applications (property_id, applicant_id)
    WHERE status IN ('submitted', 'verifying_docs', 'shortlisted');

-- 2. Discovery & Filter Indexes (Module 2)
CREATE INDEX idx_properties_search
    ON properties (status, city_id, area_id, property_type, occupancy_preference, rent_amount);
CREATE INDEX idx_properties_amenities_gin ON properties USING GIN (amenities);
CREATE INDEX idx_vendors_match ON vendors (city_id, specialty, is_available);
CREATE INDEX idx_vendors_areas_gin ON vendors USING GIN (service_areas);

-- 3. pgvector HNSW Indexes (Module 6 — Cosine Similarity)
CREATE INDEX idx_law_provisions_jurisdiction ON rental_law_provisions (jurisdiction, category);
CREATE INDEX idx_law_provisions_embedding
    ON rental_law_provisions USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_lease_clauses_embedding
    ON lease_clauses USING hnsw (embedding vector_cosine_ops);

-- 4. Full-Text Search Index for Dispute Evidence Archive (Module 9)
CREATE INDEX idx_chat_messages_fts
    ON chat_messages USING GIN (to_tsvector('english', COALESCE(content, '')));
CREATE INDEX idx_chat_messages_room_time
    ON chat_messages (room_id, created_at DESC);
CREATE INDEX idx_disputes_status_time
    ON disputes (status, created_at DESC);

-- 5. Jurisdiction-Filtered Vector Search RPC (Stage 1 of 2-Stage RAG)
-- Guarantees provincial/cantonment laws NEVER mix; always includes 'federal' baseline laws
CREATE OR REPLACE FUNCTION match_law_provisions(
    query_embedding vector(768),
    target_jurisdiction legal_jurisdiction,
    match_count INT DEFAULT 10
)
RETURNS TABLE (
    id INT,
    jurisdiction legal_jurisdiction,
    statute_name VARCHAR,
    section_number VARCHAR,
    title VARCHAR,
    category law_category,
    content TEXT,
    is_precedent BOOLEAN,
    similarity FLOAT
)
LANGUAGE sql STABLE AS $$
    SELECT
        p.id, p.jurisdiction, p.statute_name, p.section_number,
        p.title, p.category, p.content, p.is_precedent,
        1 - (p.embedding <=> query_embedding) AS similarity
    FROM rental_law_provisions p
    WHERE p.jurisdiction IN (target_jurisdiction, 'federal')
    ORDER BY p.embedding <=> query_embedding
    LIMIT match_count;
$$;

-- 6. Semantic Clause Highlighter RPC (Module 6 FE 1 + Module 8 Maintenance Lookup)
CREATE OR REPLACE FUNCTION match_lease_clauses(
    query_embedding vector(768),
    target_lease_id UUID,
    match_count INT DEFAULT 5
)
RETURNS TABLE (
    id UUID,
    clause_index SMALLINT,
    clause_heading VARCHAR,
    page_number SMALLINT,
    anonymized_text TEXT,
    similarity FLOAT
)
LANGUAGE sql STABLE AS $$
    SELECT
        c.id, c.clause_index, c.clause_heading, c.page_number,
        c.anonymized_text,
        1 - (c.embedding <=> query_embedding) AS similarity
    FROM lease_clauses c
    WHERE c.lease_id = target_lease_id
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
$$;
```

---

## 5. Storage Buckets & Media Separation

| Storage Provider | Bucket Name | Visibility | Stored Files |
|---|---|---|---|
| **Cloudinary** | `rentillect-listings` | Public (Auto-WebP) | Property listing photos (Module 2) |
| **Supabase Storage** | `verification-docs` | **Private (Signed URLs)** | Tenant CNIC front/back & income proofs (Module 4) |
| **Supabase Storage** | `leases` | **Private (Signed URLs)** | Generated *Kiraya Nama* drafts & signed E-Stamp PDFs (Module 5) |
| **Supabase Storage** | `vault` | **Private (Signed URLs)** | Police verification receipts, Rent Receipts, Legal Notices, IBFT slips, Meter photos (Modules 5 & 7) |
| **Supabase Storage** | `chat-attachments` | **Private (Signed URLs)** | Repair photos, utility bills, and chat attachments (Modules 8 & 9) |

---

## 6. Row Level Security (RLS) Policy Matrix

All tables enable `ALTER TABLE ... ENABLE ROW LEVEL SECURITY;`. FastAPI uses the Supabase `service_role` key only after verifying the user's Supabase JWT and enforcing ownership checks; frontend Supabase Realtime & direct reads follow these strict RLS rules:

| Table Group | Public (Unauthenticated) | Tenant (`auth.uid()`) | Landlord (`auth.uid()`) | Admin (`role = 'admin'`) |
|---|---|---|---|---|
| `cities`, `areas`, `rental_law_provisions`, `vendors` | Read-only *(cities/areas/laws)* | Read-only | Read-only | **Full CRUD** (manage areas, verified vendors & law updates) |
| `properties`, `property_images` | Read `status = 'active'` | Read `status = 'active'` + own leased property | Full CRUD on `owner_id = auth.uid()` | Read all + delist fraudulent listings |
| `profiles`, `user_roles` | None | Read/Update own profile | Read/Update own profile | Read all + suspend/reinstate (`account_status`) |
| `applications`, `tenant_verifications` | None | Read/Insert own (`applicant_id` / `tenant_id`) | Read/Update on properties they own | Read-only when investigating a dispute |
| `leases`, `compliance_checklists`, `vault_documents`, `lease_clauses`, `lease_ai_analyses`, `rent_payments`, `utility_handovers`, `security_settlements`, `maintenance_tickets` | None | Access strictly where `leases.tenant_id = auth.uid()` | Access strictly where `leases.landlord_id = auth.uid()` | Read-only on leases with an active `disputes` ticket |
| `lease_qa_messages` | None | Own messages on own lease | Own messages on own lease | None (private AI Q&A) |
| `chat_rooms`, `chat_messages` *(Realtime Enabled)* | None | Read/Insert where `chat_rooms.tenant_id = auth.uid()` | Read/Insert where `chat_rooms.landlord_id = auth.uid()` | Read-only via exported `evidence_pdf_path` on escalated disputes |
| `disputes` | None | Create + Read own disputes | Create + Read own disputes | **Read all + Mediate / Resolve** |

---

## 7. Cross-Module Connection Summary (Why Zero Modules Are Isolated)

| Transition | Exact Database Link |
|---|---|
| **M2 → M5 & M6** | `areas.jurisdiction` → `properties.jurisdiction` → `leases.jurisdiction` automatically drives **dynamic compliance checklist steps** AND filters `match_law_provisions()` so Cantonment/Provincial laws never mix. |
| **M3 ↔ M4** | `tenant_verifications.application_id` updates `applications.match_score` (20% weight) and `applications.status`; verified `extracted_data` auto-populates `leases` + `vault_documents` PDFs in M5. |
| **M5 → M6 & M7** | Uploading `leases.signed_pdf_path` triggers `lease_clauses` embedding + `lease_ai_analyses` audit (M6) and activates monthly `rent_payments` + `utility_handovers` (M7). |
| **M6 → M8** | When a tenant creates a `maintenance_tickets` row, the Maintenance Agent calls `match_lease_clauses()` + `match_law_provisions()` to populate `responsibility` & `responsibility_reasoning`. |
| **M8 → M7** | Completed `maintenance_tickets` with `deduct_from_security = TRUE` automatically feed `security_settlements.maintenance_deduction`. |
| **M3/M5/M7/M8 → M9** | All key lifecycle events insert structured `chat_messages` (`payment_card`, `maintenance_card`, `notice_card`) into the lease's `chat_rooms` thread, powering searchable history and Dispute Evidence PDF export. |
| **M7/M8/M9 → Admin** | Either party can escalate a Security Deposit, Rent, Maintenance, or Illegal Eviction/Utility-Cut issue into `disputes` with an auto-linked M9 `evidence_pdf_path` snapshot for Admin mediation and account/listing enforcement. |
