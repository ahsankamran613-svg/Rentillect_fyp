-- ============================================================================
-- Rentillect — Seed 001: Pakistani Cities, Areas & Legal Jurisdictions
-- ============================================================================
-- Covers all 6 local Pakistani legal regimes:
--   islamabad, punjab, sindh, kpk, balochistan, and cantonment.
-- Cantonment areas (e.g., Rawalpindi Cantt, Lahore Cantt, Clifton Cantt,
-- DHA Karachi CBC, Peshawar Cantt, Quetta Cantt) are explicitly tagged
-- 'cantonment' so they route to the Cantonments Rent Restriction Act, 1963.
-- ============================================================================

INSERT INTO cities (name, province, center_lat, center_lng) VALUES
    ('Islamabad',  'ICT',         33.6844, 73.0479),
    ('Rawalpindi', 'Punjab',      33.5651, 73.0169),
    ('Lahore',     'Punjab',      31.5204, 74.3587),
    ('Karachi',    'Sindh',       24.8607, 67.0011),
    ('Peshawar',   'KPK',         34.0151, 71.5249),
    ('Quetta',     'Balochistan', 30.1798, 66.9750)
ON CONFLICT (name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- ISLAMABAD (ICT — Islamabad Rent Restriction Ordinance, 2001)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('E-7',            'islamabad', 33.7294, 73.0454),
    ('E-11',           'islamabad', 33.6995, 72.9746),
    ('F-6',            'islamabad', 33.7297, 73.0746),
    ('F-7',            'islamabad', 33.7215, 73.0561),
    ('F-8',            'islamabad', 33.7115, 73.0389),
    ('F-10',           'islamabad', 33.6938, 73.0110),
    ('F-11',           'islamabad', 33.6846, 72.9890),
    ('G-6',            'islamabad', 33.7176, 73.0856),
    ('G-8',            'islamabad', 33.6996, 73.0510),
    ('G-9',            'islamabad', 33.6887, 73.0337),
    ('G-10',           'islamabad', 33.6793, 73.0150),
    ('G-11',           'islamabad', 33.6694, 72.9977),
    ('H-8',            'islamabad', 33.6811, 73.0652),
    ('I-8',            'islamabad', 33.6694, 73.0757),
    ('I-10',           'islamabad', 33.6492, 73.0369),
    ('Bahria Enclave', 'islamabad', 33.6885, 73.2266),
    ('DHA Islamabad',  'islamabad', 33.5323, 73.1536)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Islamabad'
ON CONFLICT (city_id, name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- RAWALPINDI (Punjab PRPA 2009 + Cantonments Rent Restriction Act, 1963)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('Satellite Town',      'punjab',     33.6362, 73.0695),
    ('Bahria Town Phase 1-8','punjab',    33.5162, 73.1038),
    ('Rawalpindi Cantt',    'cantonment', 33.5973, 73.0479),
    ('Chaklala Scheme III', 'cantonment', 33.5917, 73.0913),
    ('Saddar Cantt',        'cantonment', 33.5984, 73.0545),
    ('Askari 1-14',         'cantonment', 33.5625, 73.0731)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Rawalpindi'
ON CONFLICT (city_id, name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- LAHORE (Punjab PRPA 2009 + Cantonments Rent Restriction Act, 1963)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('Gulberg',                   'punjab',     31.5112, 74.3514),
    ('Johar Town',                'punjab',     31.4697, 74.2728),
    ('Model Town',                'punjab',     31.4839, 74.3257),
    ('Bahria Town Lahore',        'punjab',     31.3679, 74.1819),
    ('Wapda Town',                'punjab',     31.4347, 74.2654),
    ('Lahore Cantt',              'cantonment', 31.5194, 74.3822),
    ('DHA Phase 1-6 (Cantt Board)','cantonment',31.4722, 74.4106),
    ('Walton Cantt',              'cantonment', 31.4872, 74.3642)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Lahore'
ON CONFLICT (city_id, name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- KARACHI (Sindh SRPO 1979 + Cantonments Rent Restriction Act, 1963)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('Gulshan-e-Iqbal',      'sindh',      24.9204, 67.0941),
    ('PECHS',                'sindh',      24.8719, 67.0592),
    ('Nazimabad',            'sindh',      24.9142, 67.0338),
    ('Bahria Town Karachi',  'sindh',      25.0044, 67.3266),
    ('Clifton Cantt',        'cantonment', 24.8138, 67.0300),
    ('DHA Karachi (CBC)',    'cantonment', 24.8047, 67.0645),
    ('Malir Cantt',          'cantonment', 24.9482, 67.2064),
    ('Faisal Cantt',         'cantonment', 24.8920, 67.1292)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Karachi'
ON CONFLICT (city_id, name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- PESHAWAR (KP Urban Rent Restriction + Cantonments Act, 1963)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('Hayatabad',        'kpk',        33.9946, 71.4342),
    ('University Town',  'kpk',        33.9985, 71.4882),
    ('Peshawar Cantt',   'cantonment', 34.0043, 71.5425)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Peshawar'
ON CONFLICT (city_id, name) DO NOTHING;

-- ----------------------------------------------------------------------------
-- QUETTA (Balochistan Urban Rent Restriction + Cantonments Act, 1963)
-- ----------------------------------------------------------------------------
INSERT INTO areas (city_id, name, jurisdiction, center_lat, center_lng)
SELECT c.id, v.name, v.jurisdiction::legal_jurisdiction, v.lat, v.lng
FROM cities c
CROSS JOIN (VALUES
    ('Jinnah Town',  'balochistan', 30.2078, 67.0155),
    ('Model Town',   'balochistan', 30.1842, 67.0229),
    ('Quetta Cantt', 'cantonment',  30.2089, 67.0321)
) AS v(name, jurisdiction, lat, lng)
WHERE c.name = 'Quetta'
ON CONFLICT (city_id, name) DO NOTHING;
