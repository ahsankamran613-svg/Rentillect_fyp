-- ============================================================================
-- Rentillect — Migration 003: RLS Hardening, Constraints, FK Safety & Law View
-- ============================================================================
-- Addresses security, integrity, and performance findings:
--   1.3  Tightens Supabase RLS: removes direct PostgREST client write policies
--        on lifecycle, property, application, verification, chat, and dispute
--        tables (all legitimate writes go through FastAPI with service_role),
--        retaining SELECT policies required for Realtime and read access.
--        Adds a BEFORE UPDATE trigger on `profiles` blocking non-admin
--        mutations to `account_status` and `suspension_reason`.
--   1.4  Enforces UNIQUE(cloudinary_public_id) on `property_images` to prevent
--        cross-landlord asset hijacking and deletion.
--   2.5  Adds `rental_law_provisions_summary` view exposing
--        `(embedding IS NOT NULL) AS has_embedding` without transferring
--        768-float pgvector blobs.
--   3.1  Updates `maintenance_tickets.(recommended_vendor_id, assigned_vendor_id)`
--        foreign keys to `ON DELETE SET NULL` so deleting a vendor never
--        triggers an unhandled 23503 FK crash.
-- ============================================================================

-- ============================================================================
-- 1. GUARD `profiles.account_status` AND `profiles.suspension_reason` (1.3)
-- ============================================================================
CREATE OR REPLACE FUNCTION guard_profile_account_status()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public AS $$
BEGIN
    -- Allow service_role / superuser / SQL editor (auth.uid() IS NULL) and admins.
    IF auth.uid() IS NOT NULL AND NOT is_admin() THEN
        IF NEW.account_status IS DISTINCT FROM OLD.account_status
           OR NEW.suspension_reason IS DISTINCT FROM OLD.suspension_reason THEN
            RAISE EXCEPTION 'Only administrators may modify account_status or suspension_reason'
                USING ERRCODE = '42501';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_guard_account_status ON profiles;
CREATE TRIGGER trg_profiles_guard_account_status
    BEFORE UPDATE ON profiles
    FOR EACH ROW
    EXECUTE FUNCTION guard_profile_account_status();

-- Ensure non-admin profile updates cannot bypass status checks via PostgREST
DROP POLICY IF EXISTS "profiles_own_update" ON profiles;
CREATE POLICY "profiles_own_update" ON profiles
    FOR UPDATE
    USING (id = auth.uid() OR is_admin())
    WITH CHECK (
        is_admin()
        OR (
            id = auth.uid()
            AND account_status = (SELECT p.account_status FROM profiles p WHERE p.id = auth.uid())
            AND suspension_reason IS NOT DISTINCT FROM (SELECT p.suspension_reason FROM profiles p WHERE p.id = auth.uid())
        )
    );

-- ============================================================================
-- 2. LOCK DOWN DIRECT CLIENT WRITES ON LIFECYCLE & CHAT TABLES (1.3)
--    All mutations go through FastAPI (`service_role`).
--    SELECT policies remain intact (including `chat_messages` for Realtime).
-- ============================================================================

-- Properties & Images
DROP POLICY IF EXISTS "properties_owner_insert" ON properties;
DROP POLICY IF EXISTS "properties_owner_or_admin_update" ON properties;
DROP POLICY IF EXISTS "properties_owner_delete" ON properties;
DROP POLICY IF EXISTS "property_images_owner_write" ON property_images;

-- Applications & Verifications
DROP POLICY IF EXISTS "applications_applicant_insert" ON applications;
DROP POLICY IF EXISTS "applications_party_update" ON applications;
DROP POLICY IF EXISTS "verifications_tenant_insert" ON tenant_verifications;
DROP POLICY IF EXISTS "verifications_owner_update" ON tenant_verifications;

-- Leases
DROP POLICY IF EXISTS "leases_landlord_insert" ON leases;
DROP POLICY IF EXISTS "leases_party_update" ON leases;

-- Vault Documents (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "vault_documents_party_access" ON vault_documents;
DROP POLICY IF EXISTS "vault_documents_party_read" ON vault_documents;
CREATE POLICY "vault_documents_party_read" ON vault_documents
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Compliance Checklists (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "compliance_checklists_party_access" ON compliance_checklists;
DROP POLICY IF EXISTS "compliance_checklists_party_read" ON compliance_checklists;
CREATE POLICY "compliance_checklists_party_read" ON compliance_checklists
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Private Lease AI Q&A (replace FOR ALL with SELECT-only; strictly own messages)
DROP POLICY IF EXISTS "lease_qa_own_access" ON lease_qa_messages;
DROP POLICY IF EXISTS "lease_qa_own_read" ON lease_qa_messages;
CREATE POLICY "lease_qa_own_read" ON lease_qa_messages
    FOR SELECT USING (
        user_id = auth.uid() AND is_lease_party(lease_id)
    );

-- Rent Payments (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "rent_payments_party_access" ON rent_payments;
DROP POLICY IF EXISTS "rent_payments_party_read" ON rent_payments;
CREATE POLICY "rent_payments_party_read" ON rent_payments
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Utility Handovers (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "utility_handovers_party_access" ON utility_handovers;
DROP POLICY IF EXISTS "utility_handovers_party_read" ON utility_handovers;
CREATE POLICY "utility_handovers_party_read" ON utility_handovers
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Security Settlements (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "security_settlements_party_access" ON security_settlements;
DROP POLICY IF EXISTS "security_settlements_party_read" ON security_settlements;
CREATE POLICY "security_settlements_party_read" ON security_settlements
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Maintenance Tickets (replace FOR ALL with SELECT-only)
DROP POLICY IF EXISTS "maintenance_tickets_party_access" ON maintenance_tickets;
DROP POLICY IF EXISTS "maintenance_tickets_party_read" ON maintenance_tickets;
CREATE POLICY "maintenance_tickets_party_read" ON maintenance_tickets
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Chat Rooms & Messages (retain SELECT for Realtime; drop direct writes)
DROP POLICY IF EXISTS "chat_rooms_participant_access" ON chat_rooms;
DROP POLICY IF EXISTS "chat_rooms_participant_read" ON chat_rooms;
CREATE POLICY "chat_rooms_participant_read" ON chat_rooms
    FOR SELECT USING (
        landlord_id = auth.uid() OR tenant_id = auth.uid()
    );

DROP POLICY IF EXISTS "chat_messages_participant_insert" ON chat_messages;
DROP POLICY IF EXISTS "chat_messages_participant_update" ON chat_messages;

-- Disputes (retain SELECT; drop direct writes)
DROP POLICY IF EXISTS "disputes_party_insert" ON disputes;
DROP POLICY IF EXISTS "disputes_admin_update" ON disputes;

-- ============================================================================
-- 3. PREVENT CROSS-LANDLORD CLOUDINARY PUBLIC_ID HIJACKING (1.4)
--    Partial unique index scoped to landlord uploads (`rentillect/properties/...`)
--    so shared seeded demo stock photos (`rentillect-demo/...`) remain intact.
-- ============================================================================
CREATE UNIQUE INDEX IF NOT EXISTS idx_property_images_cloudinary_public_id
    ON property_images (cloudinary_public_id)
    WHERE cloudinary_public_id LIKE 'rentillect/properties/%';

-- ============================================================================
-- 4. LIGHTWEIGHT ADMIN LAW SUMMARY VIEW WITHOUT 768-FLOAT VECTORS (2.5)
-- ============================================================================
CREATE OR REPLACE VIEW rental_law_provisions_summary
WITH (security_invoker = true) AS
SELECT
    id,
    jurisdiction,
    statute_name,
    section_number,
    title,
    category,
    content,
    is_precedent,
    (embedding IS NOT NULL) AS has_embedding
FROM rental_law_provisions;

GRANT SELECT ON rental_law_provisions_summary TO authenticated, anon, service_role;

-- ============================================================================
-- 5. SAFE VENDOR DELETION: ON DELETE SET NULL ON MAINTENANCE TICKETS (3.1.6)
-- ============================================================================
DO $$
DECLARE
    fk_rec RECORD;
BEGIN
    FOR fk_rec IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'public.maintenance_tickets'::regclass
          AND contype = 'f'
          AND (
              pg_get_constraintdef(oid) LIKE '%(recommended_vendor_id)%'
              OR pg_get_constraintdef(oid) LIKE '%(assigned_vendor_id)%'
          )
    LOOP
        EXECUTE format('ALTER TABLE public.maintenance_tickets DROP CONSTRAINT %I', fk_rec.conname);
    END LOOP;
END $$;

ALTER TABLE public.maintenance_tickets
    ADD CONSTRAINT maintenance_tickets_recommended_vendor_id_fkey
        FOREIGN KEY (recommended_vendor_id) REFERENCES public.vendors(id) ON DELETE SET NULL,
    ADD CONSTRAINT maintenance_tickets_assigned_vendor_id_fkey
        FOREIGN KEY (assigned_vendor_id) REFERENCES public.vendors(id) ON DELETE SET NULL;
