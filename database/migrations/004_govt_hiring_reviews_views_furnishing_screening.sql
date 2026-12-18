-- ============================================================================
-- Rentillect — Migration 004:
--   1. Semi-Furnished Support (`furnishing_status` enum + synchronized `is_furnished`)
--   2. Government Hiring Properties (Option 3: listing mode/BPS, application fields,
--      `govt_treasury_direct` payment method, lease flag)
--   3. Smart Screening Hard Mismatch Support (`applications.applicant_gender`)
--   4. Property Views Counter + Atomic Increment RPC (`properties.view_count`)
--   5. Property Reviews Table + Public Read RLS (`property_reviews`)
-- ============================================================================

-- ============================================================================
-- 1. SEMI-FURNISHED SUPPORT (`furnishing_status`)
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'furnishing_status') THEN
        CREATE TYPE furnishing_status AS ENUM ('unfurnished', 'semi_furnished', 'furnished');
    END IF;
END $$;

ALTER TABLE properties
    ADD COLUMN IF NOT EXISTS furnishing_status furnishing_status NOT NULL DEFAULT 'unfurnished';

-- Backfill existing rows from legacy boolean `is_furnished`
UPDATE properties
SET furnishing_status = CASE
    WHEN is_furnished = TRUE THEN 'furnished'::furnishing_status
    ELSE 'unfurnished'::furnishing_status
END
WHERE furnishing_status = 'unfurnished' AND is_furnished = TRUE;

-- ============================================================================
-- 2. GOVERNMENT HIRING PROPERTIES (PAKISTAN AGPR / ESTATE OFFICE FLOW)
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'govt_hiring_mode') THEN
        CREATE TYPE govt_hiring_mode AS ENUM ('not_eligible', 'accepted', 'only');
    END IF;
END $$;

ALTER TABLE properties
    ADD COLUMN IF NOT EXISTS govt_hiring_mode govt_hiring_mode NOT NULL DEFAULT 'not_eligible',
    ADD COLUMN IF NOT EXISTS govt_hiring_bps_min SMALLINT CHECK (govt_hiring_bps_min IS NULL OR govt_hiring_bps_min BETWEEN 1 AND 22),
    ADD COLUMN IF NOT EXISTS govt_hiring_bps_max SMALLINT CHECK (govt_hiring_bps_max IS NULL OR govt_hiring_bps_max BETWEEN 1 AND 22),
    ADD COLUMN IF NOT EXISTS govt_hiring_notes TEXT;

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS is_govt_hiring BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS govt_bps_grade SMALLINT CHECK (govt_bps_grade IS NULL OR govt_bps_grade BETWEEN 1 AND 22),
    ADD COLUMN IF NOT EXISTS govt_department VARCHAR(180),
    ADD COLUMN IF NOT EXISTS govt_entitlement_ceiling NUMERIC(12, 2) CHECK (govt_entitlement_ceiling IS NULL OR govt_entitlement_ceiling >= 0);

ALTER TABLE leases
    ADD COLUMN IF NOT EXISTS is_govt_hiring BOOLEAN NOT NULL DEFAULT FALSE;

-- Add `govt_treasury_direct` to `payment_method` enum
ALTER TYPE payment_method ADD VALUE IF NOT EXISTS 'govt_treasury_direct';

-- ============================================================================
-- 3. SMART SCREENING GENDER / MISMATCH FIELD
-- ============================================================================
ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS applicant_gender VARCHAR(20)
        CHECK (applicant_gender IS NULL OR applicant_gender IN ('male', 'female', 'other'));

-- ============================================================================
-- 4. PROPERTY VIEWS COUNTER & ATOMIC INCREMENT RPC
-- ============================================================================
ALTER TABLE properties
    ADD COLUMN IF NOT EXISTS view_count INTEGER NOT NULL DEFAULT 0 CHECK (view_count >= 0);

CREATE INDEX IF NOT EXISTS idx_properties_area_views
    ON properties (area_id, status, view_count DESC);

CREATE INDEX IF NOT EXISTS idx_properties_govt_hiring
    ON properties (status, govt_hiring_mode)
    WHERE govt_hiring_mode IN ('accepted', 'only');

CREATE OR REPLACE FUNCTION increment_property_view(target_property_id UUID)
RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public AS $$
DECLARE
    new_count INTEGER;
BEGIN
    UPDATE properties
    SET view_count = COALESCE(view_count, 0) + 1
    WHERE id = target_property_id
      AND status = 'active'
    RETURNING view_count INTO new_count;

    RETURN COALESCE(new_count, 0);
END;
$$;

-- ============================================================================
-- 5. PROPERTY REVIEWS TABLE (OPEN TO ANY LOGGED-IN NON-OWNER + VERIFIED BADGE)
-- ============================================================================
CREATE TABLE IF NOT EXISTS property_reviews (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id        UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    reviewer_id        UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    rating             SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title              VARCHAR(150),
    comment            TEXT NOT NULL CHECK (char_length(trim(comment)) >= 10),
    condition_match    BOOLEAN NOT NULL DEFAULT TRUE,
    visited_at         DATE,
    is_verified        BOOLEAN NOT NULL DEFAULT FALSE,
    verification_basis VARCHAR(40) CHECK (verification_basis IS NULL OR verification_basis IN ('lease', 'application', 'chat')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (property_id, reviewer_id)
);

CREATE INDEX IF NOT EXISTS idx_property_reviews_property_time
    ON property_reviews (property_id, created_at DESC);

ALTER TABLE property_reviews ENABLE ROW LEVEL SECURITY;

-- Public read access so everyone viewing a listing can read all reviews.
-- All writes go through FastAPI (`service_role`), matching Migration 003.
DROP POLICY IF EXISTS "property_reviews_public_select" ON property_reviews;
CREATE POLICY "property_reviews_public_select" ON property_reviews
    FOR SELECT
    USING (TRUE);
