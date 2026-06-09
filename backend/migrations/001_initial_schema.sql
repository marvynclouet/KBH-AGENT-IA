-- KBH Agent System — Schéma initial Supabase
-- À exécuter dans l'éditeur SQL de Supabase

-- Grille tarifaire
CREATE TABLE IF NOT EXISTS pricing (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category VARCHAR NOT NULL,
    service_name VARCHAR NOT NULL,
    unit VARCHAR,
    base_price DECIMAL(10,2) NOT NULL,
    description TEXT,
    options JSONB,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Clients
CREATE TABLE IF NOT EXISTS clients (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR NOT NULL,
    email VARCHAR,
    phone VARCHAR,
    company VARCHAR,
    type VARCHAR,
    metricool_profile_id VARCHAR,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Devis
CREATE TABLE IF NOT EXISTS quotes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id UUID REFERENCES clients(id),
    quote_number VARCHAR UNIQUE NOT NULL,
    status VARCHAR DEFAULT 'draft',
    items JSONB NOT NULL DEFAULT '[]',
    total_ht DECIMAL(10,2),
    tva DECIMAL(5,2) DEFAULT 20,
    total_ttc DECIMAL(10,2),
    pdf_drive_url VARCHAR,
    prompt_origin TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Factures
CREATE TABLE IF NOT EXISTS invoices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    quote_id UUID REFERENCES quotes(id),
    client_id UUID REFERENCES clients(id),
    invoice_number VARCHAR UNIQUE NOT NULL,
    status VARCHAR DEFAULT 'pending',
    due_date DATE,
    paid_at TIMESTAMP WITH TIME ZONE,
    drive_folder_path VARCHAR,
    pdf_drive_url VARCHAR,
    total_ttc DECIMAL(10,2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Logs agents
CREATE TABLE IF NOT EXISTS task_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent VARCHAR NOT NULL,
    action VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    input_data JSONB,
    output_data JSONB,
    error_message TEXT,
    discord_user VARCHAR,
    duration_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Posts programmés
CREATE TABLE IF NOT EXISTS scheduled_posts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id UUID REFERENCES clients(id),
    platform VARCHAR NOT NULL,
    caption TEXT,
    hashtags TEXT,
    media_drive_url VARCHAR,
    metricool_post_id VARCHAR,
    scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR DEFAULT 'scheduled',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index utiles
CREATE INDEX IF NOT EXISTS idx_quotes_status ON quotes(status);
CREATE INDEX IF NOT EXISTS idx_quotes_created ON quotes(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status);
CREATE INDEX IF NOT EXISTS idx_task_logs_agent ON task_logs(agent);
CREATE INDEX IF NOT EXISTS idx_task_logs_created ON task_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scheduled_posts_scheduled ON scheduled_posts(scheduled_at);

-- Données initiales — grille tarifaire KBH
INSERT INTO pricing (category, service_name, unit, base_price, description) VALUES
    ('mariage', 'Séance photo mariage', 'heure', 150.00, 'Photographe professionnel sur place'),
    ('mariage', 'Montage vidéo', 'forfait', 400.00, 'Montage vidéo (prix par minute de rendu)'),
    ('mariage', 'Reportage photo complet (journée)', 'journée', 900.00, 'Couverture complète de la journée'),
    ('corporate', 'Séance photo corporate', 'heure', 120.00, 'Photos professionnelles entreprise'),
    ('corporate', 'Vidéo institutionnelle', 'forfait', 1500.00, 'Vidéo de présentation entreprise'),
    ('ads', 'Tournage publicité', 'journée', 800.00, 'Tournage et réalisation spot publicitaire'),
    ('ads', 'Motion design / animation', 'heure', 90.00, 'Animation et effets visuels'),
    ('community_management', 'Gestion réseaux sociaux', 'forfait', 500.00, 'Gestion mensuelle d''un compte (3 posts/semaine)')
ON CONFLICT DO NOTHING;
