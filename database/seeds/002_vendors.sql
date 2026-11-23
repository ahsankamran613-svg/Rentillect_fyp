-- ============================================================================
-- Rentillect — Seed 002: 36 Verified Pakistani Maintenance Technicians
-- ============================================================================
-- 6 technicians per city covering all 6 core specialties:
--   plumbing, electrical, hvac_ac, structural_seepage, gas_geyser, carpentry
-- Mapped to seeded cities & service_areas for Module 8 sector-aware matching.
-- Idempotent: skips rows if a vendor with the same phone already exists.
-- ============================================================================

WITH seed_vendors(city_name, name, phone, specialty, service_areas, visit_fee_pkr, rating) AS (
    VALUES
    -- ISLAMABAD (6)
    ('Islamabad', 'Ustad Tariq Plumbing Works',        '+923005110101', 'plumbing',           ARRAY['E-11','F-10','F-11','G-10','G-11'],         1000, 4.8),
    ('Islamabad', 'Capital Spark Electrical Services', '+923005110102', 'electrical',         ARRAY['F-6','F-7','F-8','G-6','G-8','I-8'],        1200, 4.7),
    ('Islamabad', 'Margalla Cool HVAC & Inverter AC',  '+923005110103', 'hvac_ac',            ARRAY['E-7','F-6','F-7','F-10','F-11','E-11'],     1500, 4.9),
    ('Islamabad', 'Pak Waterproofing & Seepage Care',  '+923005110104', 'structural_seepage', ARRAY['E-11','F-8','G-9','G-11','I-10','DHA Islamabad'], 1500, 4.6),
    ('Islamabad', 'SNGPL Safe Gas & Geyser Techs',     '+923005110105', 'gas_geyser',         ARRAY['G-6','G-8','G-9','G-10','H-8','I-8'],       1000, 4.7),
    ('Islamabad', 'Al-Madina Wood & Carpentry ICT',    '+923005110106', 'carpentry',          ARRAY['F-7','F-8','F-10','F-11','Bahria Enclave'], 1200, 4.5),

    -- RAWALPINDI (6)
    ('Rawalpindi', 'Pindi Sanitary & Pipe Masters',    '+923015220201', 'plumbing',           ARRAY['Rawalpindi Cantt','Saddar Cantt','Chaklala Scheme III','Askari 1-14'], 800,  4.7),
    ('Rawalpindi', 'Cantt Power & UPS Electricians',   '+923015220202', 'electrical',         ARRAY['Rawalpindi Cantt','Chaklala Scheme III','Satellite Town'],             1000, 4.8),
    ('Rawalpindi', 'Twin Cities AC & Chiller Clinic',  '+923015220203', 'hvac_ac',            ARRAY['Bahria Town Phase 1-8','Askari 1-14','Chaklala Scheme III'],           1200, 4.6),
    ('Rawalpindi', 'Potohar Roof & Seepage Solutions', '+923015220204', 'structural_seepage', ARRAY['Rawalpindi Cantt','Satellite Town','Bahria Town Phase 1-8'],           1500, 4.8),
    ('Rawalpindi', 'Raja Instant Geyser & Gas Repair', '+923015220205', 'gas_geyser',         ARRAY['Saddar Cantt','Rawalpindi Cantt','Satellite Town','Askari 1-14'],      900,  4.5),
    ('Rawalpindi', 'Chaklala Fine Furniture & Doors',  '+923015220206', 'carpentry',          ARRAY['Chaklala Scheme III','Bahria Town Phase 1-8','Askari 1-14'],           1000, 4.6),

    -- LAHORE (6)
    ('Lahore', 'Lahore Rapid Plumbers & Motors',       '+923214330301', 'plumbing',           ARRAY['Gulberg','Model Town','Johar Town','Wapda Town'],                  1000, 4.8),
    ('Lahore', 'LESCO Safe Wiring & Solar Techs',      '+923214330302', 'electrical',         ARRAY['Lahore Cantt','DHA Phase 1-6 (Cantt Board)','Walton Cantt','Gulberg'], 1200, 4.9),
    ('Lahore', 'BreezePro Inverter AC Lahore',         '+923214330303', 'hvac_ac',            ARRAY['DHA Phase 1-6 (Cantt Board)','Gulberg','Bahria Town Lahore'],     1500, 4.7),
    ('Lahore', 'Ravi Chemical Waterproofing & Civil',  '+923214330304', 'structural_seepage', ARRAY['Johar Town','Model Town','Lahore Cantt','Wapda Town'],             1500, 4.6),
    ('Lahore', 'Butt Gas & Dual-Geyser Services',      '+923214330305', 'gas_geyser',         ARRAY['Gulberg','Model Town','Walton Cantt','Lahore Cantt'],              1000, 4.7),
    ('Lahore', 'Shalimar Woodwork & Locksmiths',       '+923214330306', 'carpentry',          ARRAY['DHA Phase 1-6 (Cantt Board)','Bahria Town Lahore','Johar Town'],   1200, 4.5),

    -- KARACHI (6)
    ('Karachi', 'Karachi Sweet-Water & Plumbing Pro',  '+923332440401', 'plumbing',           ARRAY['Clifton Cantt','DHA Karachi (CBC)','PECHS'],                       1200, 4.8),
    ('Karachi', 'KE-Safe Electrical & Generator Care', '+923332440402', 'electrical',         ARRAY['Gulshan-e-Iqbal','PECHS','Nazimabad','Faisal Cantt'],              1200, 4.7),
    ('Karachi', 'Coastal AC & HVAC Specialists',       '+923332440403', 'hvac_ac',            ARRAY['Clifton Cantt','DHA Karachi (CBC)','Bahria Town Karachi'],         1500, 4.9),
    ('Karachi', 'Sindh Damp-Proof & Seepage Experts',  '+923332440404', 'structural_seepage', ARRAY['Clifton Cantt','DHA Karachi (CBC)','Gulshan-e-Iqbal','Malir Cantt'], 1800, 4.7),
    ('Karachi', 'SSGC Certified Geyser & Burner Care', '+923332440405', 'gas_geyser',         ARRAY['PECHS','Gulshan-e-Iqbal','Nazimabad','Malir Cantt'],               1000, 4.6),
    ('Karachi', 'Al-Fatah Termite & Wood Carpentry',   '+923332440406', 'carpentry',          ARRAY['DHA Karachi (CBC)','Faisal Cantt','Bahria Town Karachi'],          1200, 4.5),

    -- PESHAWAR (6)
    ('Peshawar', 'Khyber Sanitary & Plumbing Works',   '+923139550501', 'plumbing',           ARRAY['Hayatabad','University Town','Peshawar Cantt'], 800,  4.7),
    ('Peshawar', 'PESCO & UPS Electrical Solutions',   '+923139550502', 'electrical',         ARRAY['Hayatabad','University Town','Peshawar Cantt'], 900,  4.8),
    ('Peshawar', 'Abasin AC & Heating Technicians',    '+923139550503', 'hvac_ac',            ARRAY['Hayatabad','Peshawar Cantt'],                   1200, 4.6),
    ('Peshawar', 'Frontier Roof & Seepage Shield',     '+923139550504', 'structural_seepage', ARRAY['Hayatabad','University Town','Peshawar Cantt'], 1200, 4.7),
    ('Peshawar', 'Afridi Gas Heater & Geyser Repair',  '+923139550505', 'gas_geyser',         ARRAY['University Town','Peshawar Cantt','Hayatabad'], 800,  4.8),
    ('Peshawar', 'Sarhad Wood & Door Craftsmanship',   '+923139550506', 'carpentry',          ARRAY['Hayatabad','University Town','Peshawar Cantt'], 900,  4.5),

    -- QUETTA (6)
    ('Quetta', 'Bolan Plumbing & Borewell Services',   '+923348660601', 'plumbing',           ARRAY['Jinnah Town','Model Town','Quetta Cantt'], 800,  4.6),
    ('Quetta', 'QESCO & Solar Electrical Techs',       '+923348660602', 'electrical',         ARRAY['Jinnah Town','Model Town','Quetta Cantt'], 900,  4.7),
    ('Quetta', 'Chiltan Heating & HVAC Services',      '+923348660603', 'hvac_ac',            ARRAY['Quetta Cantt','Jinnah Town'],              1200, 4.5),
    ('Quetta', 'Quetta Masonry & Seepage Repair',      '+923348660604', 'structural_seepage', ARRAY['Jinnah Town','Model Town','Quetta Cantt'], 1200, 4.6),
    ('Quetta', 'Zarghoon Gas Heater & Geyser Masters', '+923348660605', 'gas_geyser',         ARRAY['Jinnah Town','Model Town','Quetta Cantt'], 800,  4.9),
    ('Quetta', 'Balochistan Wood & Window Works',      '+923348660606', 'carpentry',          ARRAY['Model Town','Quetta Cantt','Jinnah Town'], 900,  4.5)
)
INSERT INTO vendors (name, phone, specialty, city_id, service_areas, visit_fee_pkr, rating)
SELECT
    sv.name,
    sv.phone,
    sv.specialty::maintenance_category,
    c.id,
    sv.service_areas,
    sv.visit_fee_pkr,
    sv.rating
FROM seed_vendors sv
JOIN cities c ON c.name = sv.city_name
WHERE NOT EXISTS (
    SELECT 1 FROM vendors v WHERE v.phone = sv.phone
);
