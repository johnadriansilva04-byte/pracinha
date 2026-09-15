-- Instagram Command Center Database Migration
-- Focused exclusively on Instagram operations and automation

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================
-- USERS & AUTHENTICATION
-- ============================================

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(50) UNIQUE,
    avatar_url TEXT,
    role VARCHAR(50) DEFAULT 'user',
    status VARCHAR(50) DEFAULT 'active',
    last_login TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);

-- ============================================
-- INSTAGRAM CONNECTIONS
-- ============================================

CREATE TABLE IF NOT EXISTS instagram_connections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    business_account_id VARCHAR(255) NOT NULL,
    username VARCHAR(255),
    profile_picture_url TEXT,
    access_token TEXT NOT NULL,
    token_expires_at TIMESTAMP WITH TIME ZONE,
    app_id VARCHAR(255) NOT NULL,
    app_secret TEXT NOT NULL,
    connection_status VARCHAR(50) DEFAULT 'disconnected', -- connected, disconnected, error
    last_sync TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    permissions JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_instagram_connections_user_id ON instagram_connections(user_id);
CREATE INDEX IF NOT EXISTS idx_instagram_connections_status ON instagram_connections(connection_status);

-- ============================================
-- INSTAGRAM METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS instagram_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    metric_date DATE NOT NULL,
    followers INTEGER DEFAULT 0,
    reach INTEGER DEFAULT 0,
    impressions INTEGER DEFAULT 0,
    profile_views INTEGER DEFAULT 0,
    website_clicks INTEGER DEFAULT 0,
    get_directions_clicks INTEGER DEFAULT 0,
    email_contacts INTEGER DEFAULT 0,
    phone_call_clicks INTEGER DEFAULT 0,
    engagement_rate DECIMAL(5,2),
    total_interactions INTEGER DEFAULT 0,
    likes INTEGER DEFAULT 0,
    comments INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    saves INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(connection_id, metric_date)
);

CREATE INDEX IF NOT EXISTS idx_instagram_metrics_connection_date ON instagram_metrics(connection_id, metric_date DESC);

-- ============================================
-- INSTAGRAM CONTENT
-- ============================================

CREATE TABLE IF NOT EXISTS instagram_content (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    instagram_id VARCHAR(255) UNIQUE NOT NULL,
    content_type VARCHAR(50) NOT NULL, -- post, reel, story
    media_url TEXT,
    thumbnail_url TEXT,
    caption TEXT,
    timestamp TIMESTAMP WITH TIME ZONE,
    likes_count INTEGER DEFAULT 0,
    comments_count INTEGER DEFAULT 0,
    shares_count INTEGER DEFAULT 0,
    saves_count INTEGER DEFAULT 0,
    impressions INTEGER DEFAULT 0,
    reach INTEGER DEFAULT 0,
    engagement_rate DECIMAL(5,2),
    permalink TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_instagram_content_connection ON instagram_content(connection_id);
CREATE INDEX IF NOT EXISTS idx_instagram_content_type ON instagram_content(content_type);
CREATE INDEX IF NOT EXISTS idx_instagram_content_timestamp ON instagram_content(timestamp DESC);

-- ============================================
-- INSTAGRAM COMMENTS
-- ============================================

CREATE TABLE IF NOT EXISTS instagram_comments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    content_id UUID REFERENCES instagram_content(id) ON DELETE CASCADE,
    instagram_comment_id VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(255) NOT NULL,
    user_id VARCHAR(255),
    comment_text TEXT NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(50) DEFAULT 'pending', -- pending, responded, ignored, needs_human
    response_text TEXT,
    responded_at TIMESTAMP WITH TIME ZONE,
    responded_by_bot BOOLEAN DEFAULT false,
    is_hidden BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_instagram_comments_connection ON instagram_comments(connection_id);
CREATE INDEX IF NOT EXISTS idx_instagram_comments_content ON instagram_comments(content_id);
CREATE INDEX IF NOT EXISTS idx_instagram_comments_status ON instagram_comments(status);
CREATE INDEX IF NOT EXISTS idx_instagram_comments_timestamp ON instagram_comments(timestamp DESC);

-- ============================================
-- INSTAGRAM DIRECT MESSAGES
-- ============================================

CREATE TABLE IF NOT EXISTS instagram_direct_conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    instagram_conversation_id VARCHAR(255) UNIQUE NOT NULL,
    participant_username VARCHAR(255),
    participant_id VARCHAR(255),
    last_message TEXT,
    last_message_timestamp TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'active', -- active, archived, closed
    is_bot_handled BOOLEAN DEFAULT false,
    needs_human_attention BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_instagram_direct_conversations_connection ON instagram_direct_conversations(connection_id);
CREATE INDEX IF NOT EXISTS idx_instagram_direct_conversations_status ON instagram_direct_conversations(status);
CREATE INDEX IF NOT EXISTS idx_instagram_direct_conversations_timestamp ON instagram_direct_conversations(last_message_timestamp DESC);

CREATE TABLE IF NOT EXISTS instagram_direct_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID REFERENCES instagram_direct_conversations(id) ON DELETE CASCADE,
    instagram_message_id VARCHAR(255) UNIQUE NOT NULL,
    direction VARCHAR(20) NOT NULL, -- inbound, outbound
    message_text TEXT,
    attachment_url TEXT,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    is_from_bot BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_instagram_direct_messages_conversation ON instagram_direct_messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_instagram_direct_messages_timestamp ON instagram_direct_messages(timestamp DESC);

-- ============================================
-- BOT CONFIGURATION
-- ============================================

CREATE TABLE IF NOT EXISTS bot_configurations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    bot_name VARCHAR(255) DEFAULT 'Bot Instagram',
    tone VARCHAR(50) DEFAULT 'friendly', -- friendly, professional, casual, formal
    formality VARCHAR(50) DEFAULT 'casual',
    use_emojis BOOLEAN DEFAULT true,
    max_response_length INTEGER DEFAULT 280,
    automation_level VARCHAR(50) DEFAULT 'automatic', -- automatic, approval, manual
    personality JSONB,
    forbidden_words TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bot_configurations_connection ON bot_configurations(connection_id);

-- ============================================
-- BOT KNOWLEDGE BASE
-- ============================================

CREATE TABLE IF NOT EXISTS bot_knowledge_base (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    category VARCHAR(100),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    keywords TEXT[],
    priority INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bot_knowledge_base_connection ON bot_knowledge_base(connection_id);
CREATE INDEX IF NOT EXISTS idx_bot_knowledge_base_category ON bot_knowledge_base(category);
CREATE INDEX IF NOT EXISTS idx_bot_knowledge_base_active ON bot_knowledge_base(is_active);

-- ============================================
-- BOT CONVERSATION MEMORY
-- ============================================

CREATE TABLE IF NOT EXISTS bot_conversation_memory (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID REFERENCES instagram_direct_conversations(id) ON DELETE CASCADE,
    context_key VARCHAR(255) NOT NULL,
    context_value TEXT NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bot_conversation_memory_conversation ON bot_conversation_memory(conversation_id);
CREATE INDEX IF NOT EXISTS idx_bot_conversation_memory_expires ON bot_conversation_memory(expires_at);

-- ============================================
-- AUTOMATION RULES
-- ============================================

CREATE TABLE IF NOT EXISTS automation_rules (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    rule_name VARCHAR(255) NOT NULL,
    trigger_type VARCHAR(50) NOT NULL, -- keyword, intent, sentiment
    trigger_value TEXT NOT NULL,
    action_type VARCHAR(50) NOT NULL, -- respond, send_link, send_whatsapp, transfer_human, ignore
    action_value TEXT,
    response_template TEXT,
    is_active BOOLEAN DEFAULT true,
    priority INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_automation_rules_connection ON automation_rules(connection_id);
CREATE INDEX IF NOT EXISTS idx_automation_rules_active ON automation_rules(is_active);

-- ============================================
-- LINKS
-- ============================================

CREATE TABLE IF NOT EXISTS authorized_links (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    link_name VARCHAR(255) NOT NULL,
    link_url TEXT NOT NULL,
    link_type VARCHAR(50) NOT NULL, -- whatsapp, catalog, site, product, form, location, menu, other
    description TEXT,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_authorized_links_connection ON authorized_links(connection_id);
CREATE INDEX IF NOT EXISTS idx_authorized_links_type ON authorized_links(link_type);

-- ============================================
-- WHATSAPP CONFIGURATION
-- ============================================

CREATE TABLE IF NOT EXISTS whatsapp_configuration (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    phone_number VARCHAR(50) NOT NULL,
    whatsapp_link TEXT NOT NULL,
    default_message TEXT DEFAULT 'Olá! Vim pelo Instagram e gostaria de saber mais.',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_whatsapp_configuration_connection ON whatsapp_configuration(connection_id);

-- ============================================
-- LEADS
-- ============================================

CREATE TABLE IF NOT EXISTS leads (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    username VARCHAR(255),
    instagram_user_id VARCHAR(255),
    source_type VARCHAR(50) NOT NULL, -- comment, direct
    source_id UUID,
    interest_topic TEXT,
    status VARCHAR(50) DEFAULT 'new', -- new, conversing, interested, sent_whatsapp, converted, lost
    qualification_score INTEGER DEFAULT 0,
    notes TEXT,
    sent_to_whatsapp_at TIMESTAMP WITH TIME ZONE,
    converted_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_leads_connection ON leads(connection_id);
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_source ON leads(source_type);
CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at DESC);

-- ============================================
-- ALERTS
-- ============================================

CREATE TABLE IF NOT EXISTS alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    alert_type VARCHAR(50) NOT NULL, -- new_comment, important_message, potential_lead, complaint, performance_drop, high_performing_content, connection_error, bot_insufficient_info, needs_human
    severity VARCHAR(50) DEFAULT 'info', -- info, warning, error, critical
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    related_id UUID,
    is_read BOOLEAN DEFAULT false,
    is_resolved BOOLEAN DEFAULT false,
    resolved_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_alerts_connection ON alerts(connection_id);
CREATE INDEX IF NOT EXISTS idx_alerts_type ON alerts(alert_type);
CREATE INDEX IF NOT EXISTS idx_alerts_read ON alerts(is_read);
CREATE INDEX IF NOT EXISTS idx_alerts_created_at ON alerts(created_at DESC);

-- ============================================
-- DIAGNOSTICS
-- ============================================

CREATE TABLE IF NOT EXISTS diagnostics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE CASCADE,
    diagnostic_date DATE NOT NULL,
    metric_name VARCHAR(255) NOT NULL,
    current_value DECIMAL(10,2),
    previous_value DECIMAL(10,2),
    change_percent DECIMAL(5,2),
    interpretation TEXT,
    recommendation TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(connection_id, diagnostic_date, metric_name)
);

CREATE INDEX IF NOT EXISTS idx_diagnostics_connection_date ON diagnostics(connection_id, diagnostic_date DESC);

-- ============================================
-- LOGS
-- ============================================

CREATE TABLE IF NOT EXISTS logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    level VARCHAR(20) NOT NULL, -- info, warning, error, debug
    message TEXT NOT NULL,
    context JSONB,
    source VARCHAR(100), -- system, api, frontend, bot, sync
    connection_id UUID REFERENCES instagram_connections(id) ON DELETE SET NULL,
    user_id UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_logs_level ON logs(level);
CREATE INDEX IF NOT EXISTS idx_logs_source ON logs(source);
CREATE INDEX IF NOT EXISTS idx_logs_connection ON logs(connection_id);
CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs(created_at DESC);

-- ============================================
-- TRIGGER FOR UPDATED_AT
-- ============================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to all tables with updated_at
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instagram_connections_updated_at ON instagram_connections;
CREATE TRIGGER update_instagram_connections_updated_at BEFORE UPDATE ON instagram_connections
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instagram_metrics_updated_at ON instagram_metrics;
CREATE TRIGGER update_instagram_metrics_updated_at BEFORE UPDATE ON instagram_metrics
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instagram_content_updated_at ON instagram_content;
CREATE TRIGGER update_instagram_content_updated_at BEFORE UPDATE ON instagram_content
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instagram_comments_updated_at ON instagram_comments;
CREATE TRIGGER update_instagram_comments_updated_at BEFORE UPDATE ON instagram_comments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instagram_direct_conversations_updated_at ON instagram_direct_conversations;
CREATE TRIGGER update_instagram_direct_conversations_updated_at BEFORE UPDATE ON instagram_direct_conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_bot_configurations_updated_at ON bot_configurations;
CREATE TRIGGER update_bot_configurations_updated_at BEFORE UPDATE ON bot_configurations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_bot_knowledge_base_updated_at ON bot_knowledge_base;
CREATE TRIGGER update_bot_knowledge_base_updated_at BEFORE UPDATE ON bot_knowledge_base
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_automation_rules_updated_at ON automation_rules;
CREATE TRIGGER update_automation_rules_updated_at BEFORE UPDATE ON automation_rules
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_authorized_links_updated_at ON authorized_links;
CREATE TRIGGER update_authorized_links_updated_at BEFORE UPDATE ON authorized_links
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_whatsapp_configuration_updated_at ON whatsapp_configuration;
CREATE TRIGGER update_whatsapp_configuration_updated_at BEFORE UPDATE ON whatsapp_configuration
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_leads_updated_at ON leads;
CREATE TRIGGER update_leads_updated_at BEFORE UPDATE ON leads
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_diagnostics_updated_at ON diagnostics;
CREATE TRIGGER update_diagnostics_updated_at BEFORE UPDATE ON diagnostics
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- DEFAULT ADMIN USER
-- ============================================

INSERT INTO users (email, password_hash, name, role, status)
VALUES ('admin@instagram-command.com', 'demo-password-hash', 'Admin Instagram Command', 'admin', 'active')
ON CONFLICT (email) DO NOTHING;

-- ============================================
-- ROW LEVEL SECURITY
-- ============================================

-- Enable RLS on sensitive tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE instagram_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE bot_configurations ENABLE ROW LEVEL SECURITY;
ALTER TABLE bot_knowledge_base ENABLE ROW LEVEL SECURITY;
ALTER TABLE automation_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE authorized_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE whatsapp_configuration ENABLE ROW LEVEL SECURITY;

-- Users table policies
CREATE POLICY "Allow public insert on users" ON users
FOR INSERT
TO anon, authenticated
WITH CHECK (true);

CREATE POLICY "Allow public select on users" ON users
FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY "Allow authenticated update on users" ON users
FOR UPDATE
TO authenticated
USING (true)
WITH CHECK (true);

-- Instagram connections policies (user can only see their own connections)
CREATE POLICY "Users can view own connections" ON instagram_connections
FOR SELECT
TO authenticated
USING (user_id = auth.uid());

CREATE POLICY "Users can insert own connections" ON instagram_connections
FOR INSERT
TO authenticated
WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can update own connections" ON instagram_connections
FOR UPDATE
TO authenticated
USING (user_id = auth.uid())
WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can delete own connections" ON instagram_connections
FOR DELETE
TO authenticated
USING (user_id = auth.uid());

-- Similar RLS policies for other sensitive tables...
-- (Implementing per-table isolation based on connection_id)
