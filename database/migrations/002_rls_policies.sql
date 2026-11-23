-- ============================================================================
-- Rentillect — Migration 002: Triggers, RLS Policies, Storage & Realtime
-- ============================================================================
-- Enforces the exact Row Level Security matrix from schema_design.md,
-- attaches updated_at triggers, provisions 4 private Supabase Storage buckets,
-- and enables Realtime replication on chat_messages.
-- ============================================================================

-- ============================================================================
-- 1. AUTOMATIC updated_at TRIGGER
-- ============================================================================
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON profiles FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_properties_updated_at
    BEFORE UPDATE ON properties FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_applications_updated_at
    BEFORE UPDATE ON applications FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_tenant_verifications_updated_at
    BEFORE UPDATE ON tenant_verifications FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_leases_updated_at
    BEFORE UPDATE ON leases FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_security_settlements_updated_at
    BEFORE UPDATE ON security_settlements FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_maintenance_tickets_updated_at
    BEFORE UPDATE ON maintenance_tickets FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_disputes_updated_at
    BEFORE UPDATE ON disputes FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================================
-- 2. RLS HELPER FUNCTIONS (SECURITY DEFINER to prevent recursive RLS checks)
-- ============================================================================
CREATE OR REPLACE FUNCTION is_admin()
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.user_roles
        WHERE user_id = auth.uid() AND role = 'admin'
    );
$$;

CREATE OR REPLACE FUNCTION is_lease_party(target_lease_id UUID)
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.leases
        WHERE id = target_lease_id
          AND (landlord_id = auth.uid() OR tenant_id = auth.uid())
    );
$$;

CREATE OR REPLACE FUNCTION lease_has_active_dispute(target_lease_id UUID)
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.disputes
        WHERE lease_id = target_lease_id
          AND status IN ('open', 'under_mediation')
    );
$$;

-- ============================================================================
-- 3. ENABLE ROW LEVEL SECURITY ON ALL 23 TABLES
-- ============================================================================
ALTER TABLE profiles               ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_roles             ENABLE ROW LEVEL SECURITY;
ALTER TABLE cities                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE areas                  ENABLE ROW LEVEL SECURITY;
ALTER TABLE properties             ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_images        ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications           ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_verifications   ENABLE ROW LEVEL SECURITY;
ALTER TABLE leases                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE vault_documents        ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance_checklists  ENABLE ROW LEVEL SECURITY;
ALTER TABLE rental_law_provisions  ENABLE ROW LEVEL SECURITY;
ALTER TABLE lease_clauses          ENABLE ROW LEVEL SECURITY;
ALTER TABLE lease_ai_analyses      ENABLE ROW LEVEL SECURITY;
ALTER TABLE lease_qa_messages      ENABLE ROW LEVEL SECURITY;
ALTER TABLE rent_payments          ENABLE ROW LEVEL SECURITY;
ALTER TABLE utility_handovers      ENABLE ROW LEVEL SECURITY;
ALTER TABLE security_settlements   ENABLE ROW LEVEL SECURITY;
ALTER TABLE vendors                ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_tickets    ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_rooms             ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages          ENABLE ROW LEVEL SECURITY;
ALTER TABLE disputes               ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- 4. REFERENCE / CATALOG TABLES (cities, areas, rental_law_provisions, vendors)
-- ============================================================================
CREATE POLICY "cities_public_read" ON cities
    FOR SELECT USING (true);
CREATE POLICY "cities_admin_all" ON cities
    FOR ALL USING (is_admin()) WITH CHECK (is_admin());

CREATE POLICY "areas_public_read" ON areas
    FOR SELECT USING (true);
CREATE POLICY "areas_admin_all" ON areas
    FOR ALL USING (is_admin()) WITH CHECK (is_admin());

CREATE POLICY "laws_public_read" ON rental_law_provisions
    FOR SELECT USING (true);
CREATE POLICY "laws_admin_all" ON rental_law_provisions
    FOR ALL USING (is_admin()) WITH CHECK (is_admin());

CREATE POLICY "vendors_auth_read" ON vendors
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "vendors_admin_all" ON vendors
    FOR ALL USING (is_admin()) WITH CHECK (is_admin());

-- ============================================================================
-- 5. IDENTITY TABLES (profiles, user_roles)
-- ============================================================================
CREATE POLICY "profiles_own_read" ON profiles
    FOR SELECT USING (id = auth.uid() OR is_admin());
CREATE POLICY "profiles_own_insert" ON profiles
    FOR INSERT WITH CHECK (id = auth.uid());
CREATE POLICY "profiles_own_update" ON profiles
    FOR UPDATE USING (id = auth.uid() OR is_admin())
    WITH CHECK (id = auth.uid() OR is_admin());

CREATE POLICY "user_roles_own_read" ON user_roles
    FOR SELECT USING (user_id = auth.uid() OR is_admin());
-- Users may self-grant landlord/tenant dual-role, NEVER admin
CREATE POLICY "user_roles_self_grant_non_admin" ON user_roles
    FOR INSERT WITH CHECK (
        user_id = auth.uid() AND role IN ('landlord', 'tenant')
    );
CREATE POLICY "user_roles_admin_all" ON user_roles
    FOR ALL USING (is_admin()) WITH CHECK (is_admin());

-- ============================================================================
-- 6. PROPERTIES & IMAGES (Module 2)
-- ============================================================================
CREATE POLICY "properties_public_active_read" ON properties
    FOR SELECT USING (
        status = 'active'
        OR owner_id = auth.uid()
        OR is_admin()
        OR EXISTS (
            SELECT 1 FROM leases l
            WHERE l.property_id = properties.id AND l.tenant_id = auth.uid()
        )
    );
CREATE POLICY "properties_owner_insert" ON properties
    FOR INSERT WITH CHECK (owner_id = auth.uid());
CREATE POLICY "properties_owner_or_admin_update" ON properties
    FOR UPDATE USING (owner_id = auth.uid() OR is_admin())
    WITH CHECK (owner_id = auth.uid() OR is_admin());
CREATE POLICY "properties_owner_delete" ON properties
    FOR DELETE USING (owner_id = auth.uid());

CREATE POLICY "property_images_read" ON property_images
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM properties p
            WHERE p.id = property_images.property_id
              AND (
                  p.status = 'active'
                  OR p.owner_id = auth.uid()
                  OR is_admin()
                  OR EXISTS (
                      SELECT 1 FROM leases l
                      WHERE l.property_id = p.id AND l.tenant_id = auth.uid()
                  )
              )
        )
    );
CREATE POLICY "property_images_owner_write" ON property_images
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM properties p
            WHERE p.id = property_images.property_id AND p.owner_id = auth.uid()
        )
    ) WITH CHECK (
        EXISTS (
            SELECT 1 FROM properties p
            WHERE p.id = property_images.property_id AND p.owner_id = auth.uid()
        )
    );

-- ============================================================================
-- 7. APPLICATIONS & VERIFICATIONS (Modules 3 & 4)
-- ============================================================================
CREATE POLICY "applications_party_read" ON applications
    FOR SELECT USING (
        applicant_id = auth.uid()
        OR EXISTS (
            SELECT 1 FROM properties p
            WHERE p.id = applications.property_id AND p.owner_id = auth.uid()
        )
        OR (
            is_admin() AND EXISTS (
                SELECT 1 FROM disputes d
                WHERE d.property_id = applications.property_id
                  AND d.status IN ('open', 'under_mediation')
            )
        )
    );
CREATE POLICY "applications_applicant_insert" ON applications
    FOR INSERT WITH CHECK (applicant_id = auth.uid());
CREATE POLICY "applications_party_update" ON applications
    FOR UPDATE USING (
        applicant_id = auth.uid()
        OR EXISTS (
            SELECT 1 FROM properties p
            WHERE p.id = applications.property_id AND p.owner_id = auth.uid()
        )
    );

CREATE POLICY "verifications_party_read" ON tenant_verifications
    FOR SELECT USING (
        tenant_id = auth.uid()
        OR EXISTS (
            SELECT 1 FROM applications a
            JOIN properties p ON p.id = a.property_id
            WHERE a.id = tenant_verifications.application_id AND p.owner_id = auth.uid()
        )
        OR (
            is_admin() AND EXISTS (
                SELECT 1 FROM disputes d
                WHERE (d.raised_by = tenant_verifications.tenant_id OR d.against_user_id = tenant_verifications.tenant_id)
                  AND d.status IN ('open', 'under_mediation')
            )
        )
    );
CREATE POLICY "verifications_tenant_insert" ON tenant_verifications
    FOR INSERT WITH CHECK (tenant_id = auth.uid());
CREATE POLICY "verifications_owner_update" ON tenant_verifications
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM applications a
            JOIN properties p ON p.id = a.property_id
            WHERE a.id = tenant_verifications.application_id AND p.owner_id = auth.uid()
        )
    );

-- ============================================================================
-- 8. LEASE LIFECYCLE TABLES (Modules 5, 6, 7 & 8)
-- ============================================================================
CREATE POLICY "leases_party_read" ON leases
    FOR SELECT USING (
        landlord_id = auth.uid()
        OR tenant_id = auth.uid()
        OR (is_admin() AND lease_has_active_dispute(id))
    );
CREATE POLICY "leases_landlord_insert" ON leases
    FOR INSERT WITH CHECK (landlord_id = auth.uid());
CREATE POLICY "leases_party_update" ON leases
    FOR UPDATE USING (landlord_id = auth.uid() OR tenant_id = auth.uid());

CREATE POLICY "vault_documents_party_access" ON vault_documents
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

CREATE POLICY "compliance_checklists_party_access" ON compliance_checklists
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

CREATE POLICY "lease_clauses_party_read" ON lease_clauses
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

CREATE POLICY "lease_ai_analyses_party_read" ON lease_ai_analyses
    FOR SELECT USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    );

-- Private AI Q&A: strictly own messages on own lease (no Admin access)
CREATE POLICY "lease_qa_own_access" ON lease_qa_messages
    FOR ALL USING (
        user_id = auth.uid() AND is_lease_party(lease_id)
    ) WITH CHECK (
        user_id = auth.uid() AND is_lease_party(lease_id)
    );

CREATE POLICY "rent_payments_party_access" ON rent_payments
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

CREATE POLICY "utility_handovers_party_access" ON utility_handovers
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

CREATE POLICY "security_settlements_party_access" ON security_settlements
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

CREATE POLICY "maintenance_tickets_party_access" ON maintenance_tickets
    FOR ALL USING (
        is_lease_party(lease_id) OR (is_admin() AND lease_has_active_dispute(lease_id))
    ) WITH CHECK (is_lease_party(lease_id));

-- ============================================================================
-- 9. CONTEXT-AWARE CHAT (Module 9 — Realtime Enabled)
-- ============================================================================
CREATE POLICY "chat_rooms_participant_access" ON chat_rooms
    FOR ALL USING (
        landlord_id = auth.uid() OR tenant_id = auth.uid()
    ) WITH CHECK (
        landlord_id = auth.uid() OR tenant_id = auth.uid()
    );

CREATE POLICY "chat_messages_participant_read" ON chat_messages
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM chat_rooms r
            WHERE r.id = chat_messages.room_id
              AND (r.landlord_id = auth.uid() OR r.tenant_id = auth.uid())
        )
    );
CREATE POLICY "chat_messages_participant_insert" ON chat_messages
    FOR INSERT WITH CHECK (
        sender_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM chat_rooms r
            WHERE r.id = chat_messages.room_id
              AND (r.landlord_id = auth.uid() OR r.tenant_id = auth.uid())
        )
    );
CREATE POLICY "chat_messages_participant_update" ON chat_messages
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM chat_rooms r
            WHERE r.id = chat_messages.room_id
              AND (r.landlord_id = auth.uid() OR r.tenant_id = auth.uid())
        )
    );

-- ============================================================================
-- 10. ESCALATED DISPUTES (Admin Mediation)
-- ============================================================================
CREATE POLICY "disputes_party_or_admin_read" ON disputes
    FOR SELECT USING (
        raised_by = auth.uid() OR against_user_id = auth.uid() OR is_admin()
    );
CREATE POLICY "disputes_party_insert" ON disputes
    FOR INSERT WITH CHECK (raised_by = auth.uid());
CREATE POLICY "disputes_admin_update" ON disputes
    FOR UPDATE USING (is_admin()) WITH CHECK (is_admin());

-- ============================================================================
-- 11. PRIVATE SUPABASE STORAGE BUCKETS (4 Buckets — Signed URLs Only)
-- ============================================================================
INSERT INTO storage.buckets (id, name, public)
VALUES
    ('verification-docs', 'verification-docs', FALSE),
    ('leases',            'leases',            FALSE),
    ('vault',             'vault',             FALSE),
    ('chat-attachments',  'chat-attachments',  FALSE)
ON CONFLICT (id) DO NOTHING;

-- ============================================================================
-- 12. ENABLE SUPABASE REALTIME ON chat_messages
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime'
          AND schemaname = 'public'
          AND tablename = 'chat_messages'
    ) THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE chat_messages;
    END IF;
END $$;
