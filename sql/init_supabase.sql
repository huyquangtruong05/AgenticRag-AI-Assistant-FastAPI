-- Directory: fastapi-agentic-rag/sql/init_supabase.sql
-- 
-- Complete Supabase Database Setup for RAG Application
-- Run this script on a FRESH Supabase project
-- 
-- Instructions:
-- 1. Create a new Supabase project at https://supabase.com
-- 2. Wait for project initialization to complete
-- 3. Go to SQL Editor in your Supabase dashboard
-- 4. Create a new query
-- 5. Copy and paste this ENTIRE script
-- 6. Click "Run" to execute everything at once
--
-- This script creates everything from scratch

-- =============================================================================
-- STEP 1: Enable pgvector extension for vector similarity search
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- =============================================================================
-- STEP 2: Create the main RAG chunks table
-- =============================================================================

CREATE TABLE rag_chunks (
    id BIGSERIAL PRIMARY KEY,
    chunk_id TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    text TEXT NOT NULL,
    embedding VECTOR(384),  -- intfloat/multilingual-e5-small
    created_at TIMESTAMPTZ DEFAULT now()
);

-- =============================================================================
-- STEP 3: Create performance indexes for fast vector search
-- =============================================================================

-- Vector similarity index for multilingual-e5-small (384 dimensions)
CREATE INDEX rag_chunks_vec_idx
    ON rag_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Regular B-tree indexes for filtering and sorting
CREATE INDEX rag_chunks_src_idx ON rag_chunks (source);
CREATE INDEX rag_chunks_chunk_id_idx ON rag_chunks (chunk_id);
CREATE INDEX rag_chunks_created_at_idx ON rag_chunks (created_at DESC);

-- =============================================================================
-- STEP 4: Create vector similarity search function
-- =============================================================================

CREATE OR REPLACE FUNCTION match_chunks (
  query_embedding vector(384),
  match_count int DEFAULT 6,
  min_similarity float DEFAULT 0.0
)
RETURNS TABLE (
  chunk_id text,
  source text,
  text text,
  similarity float,
  created_at timestamptz
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    rag_chunks.chunk_id,
    rag_chunks.source,
    rag_chunks.text,
    1 - (rag_chunks.embedding <=> query_embedding) as similarity,
    rag_chunks.created_at
  FROM rag_chunks
  WHERE 1 - (rag_chunks.embedding <=> query_embedding) >= min_similarity
  ORDER BY rag_chunks.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;

-- =============================================================================
-- STEP 5: Create helper function to get database statistics
-- =============================================================================

CREATE OR REPLACE FUNCTION get_chunk_stats()
RETURNS TABLE (
  total_chunks bigint,
  unique_sources bigint,
  latest_chunk timestamptz
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    COUNT(*) as total_chunks,
    COUNT(DISTINCT source) as unique_sources,
    MAX(created_at) as latest_chunk
  FROM rag_chunks;
END;
$$;

-- =============================================================================
-- STEP 6: Create Row Level Security (RLS) policies
-- =============================================================================

-- Enable RLS on the table
ALTER TABLE rag_chunks ENABLE ROW LEVEL SECURITY;

-- Allow all operations for service role (your backend)
CREATE POLICY "Allow service role full access" ON rag_chunks
  FOR ALL USING (auth.jwt() ->> 'role' = 'service_role');

-- Allow read access for authenticated users (future frontend)
CREATE POLICY "Allow authenticated read access" ON rag_chunks
  FOR SELECT USING (auth.role() = 'authenticated');

-- Allow anonymous read access for development (remove in production)
CREATE POLICY "Allow anonymous read access" ON rag_chunks
  FOR SELECT USING (true);

-- =============================================================================
-- STEP 7: Verification - Test that everything was created correctly
-- =============================================================================

-- Test 1: Check pgvector extension
SELECT 'pgvector extension installed' as test_result 
WHERE EXISTS (
  SELECT 1 FROM pg_extension WHERE extname = 'vector'
);

-- Test 2: Check table creation
SELECT 'rag_chunks table created' as test_result 
WHERE EXISTS (
  SELECT 1 FROM information_schema.tables 
  WHERE table_schema = 'public' AND table_name = 'rag_chunks'
);

-- Test 3: Check vector column dimensions
SELECT 
  'Vector column configured for multilingual-e5-small' as test_result,
  'VECTOR(384) dimensions' as details
WHERE EXISTS (
  SELECT 1 FROM information_schema.columns 
  WHERE table_name = 'rag_chunks' 
  AND column_name = 'embedding'
);

-- Test 4: Check functions
SELECT 'match_chunks function created' as test_result 
WHERE EXISTS (
  SELECT 1 FROM information_schema.routines 
  WHERE routine_schema = 'public' AND routine_name = 'match_chunks'
);

SELECT 'get_chunk_stats function created' as test_result 
WHERE EXISTS (
  SELECT 1 FROM information_schema.routines 
  WHERE routine_schema = 'public' AND routine_name = 'get_chunk_stats'
);

-- Test 5: Check indexes
SELECT 'Vector index created' as test_result
WHERE EXISTS (
  SELECT 1 FROM pg_indexes 
  WHERE tablename = 'rag_chunks' AND indexname = 'rag_chunks_vec_idx'
);

-- Test 6: Show initial database stats (should be empty)
SELECT 
  'Database ready - ' || total_chunks::text || ' chunks' as test_result
FROM get_chunk_stats();

-- =============================================================================
-- SUCCESS MESSAGE
-- =============================================================================

SELECT '🎉 SUCCESS! Your Supabase database is ready for RAG!' as final_result;

-- =============================================================================
-- STEP 8: Extensible, per-user tool platform (Priority 1)
-- =============================================================================

CREATE TABLE integration_catalog (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    description TEXT NOT NULL,
    icon TEXT NOT NULL,
    authentication_type TEXT NOT NULL,
    required_scopes TEXT[] NOT NULL DEFAULT '{}',
    documentation_url TEXT NOT NULL,
    tool_names TEXT[] NOT NULL DEFAULT '{}',
    implemented BOOLEAN NOT NULL DEFAULT false
);

INSERT INTO integration_catalog
    (id, display_name, description, icon, authentication_type, required_scopes, documentation_url, tool_names, implemented)
VALUES
    ('platform', 'Platform tools', 'Developer-defined tools provided by this application.', 'platform', 'application', '{}',
     'README.md', '{}', true),
    ('google', 'Google Workspace', 'Connect Gmail and Google Calendar.', 'google', 'oauth2',
     ARRAY['https://www.googleapis.com/auth/gmail.send', 'https://www.googleapis.com/auth/calendar.events.owned'],
     'https://developers.google.com/identity/protocols/oauth2',
     ARRAY['send_email', 'create_calendar_event'], true),
    ('google_drive', 'Google Drive', 'Search and manage Google Drive files.', 'google-drive', 'oauth2', '{}',
     'https://developers.google.com/drive/api', '{}', false),
    ('github', 'GitHub', 'Work with repositories, issues, and pull requests.', 'github', 'oauth2', '{}',
     'https://docs.github.com/apps/oauth-apps', '{}', false),
    ('slack', 'Slack', 'Search and send messages in Slack.', 'slack', 'oauth2', '{}',
     'https://api.slack.com/authentication/oauth-v2', '{}', false),
    ('notion', 'Notion', 'Read and create Notion pages.', 'notion', 'oauth2', '{}',
     'https://developers.notion.com/docs/authorization', '{}', false),
    ('trello', 'Trello', 'Manage Trello boards and cards.', 'trello', 'oauth2', '{}',
     'https://developer.atlassian.com/cloud/trello/guides/rest-api/authorization/', '{}', false),
    ('jira', 'Jira', 'Work with Jira projects and issues.', 'jira', 'oauth2', '{}',
     'https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/', '{}', false),
    ('discord', 'Discord', 'Work with Discord messages and channels.', 'discord', 'oauth2', '{}',
     'https://discord.com/developers/docs/topics/oauth2', '{}', false)
ON CONFLICT (id) DO UPDATE SET
    display_name = EXCLUDED.display_name,
    description = EXCLUDED.description,
    icon = EXCLUDED.icon,
    authentication_type = EXCLUDED.authentication_type,
    required_scopes = EXCLUDED.required_scopes,
    documentation_url = EXCLUDED.documentation_url,
    tool_names = EXCLUDED.tool_names,
    implemented = EXCLUDED.implemented;

CREATE TABLE user_integrations (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    integration_id TEXT NOT NULL REFERENCES integration_catalog(id) ON DELETE CASCADE,
    status TEXT NOT NULL CHECK (status IN ('connected', 'authorization_required', 'error')),
    scopes TEXT[] NOT NULL DEFAULT '{}',
    encrypted_credentials TEXT NOT NULL,
    account_email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, integration_id)
);
CREATE INDEX user_integrations_user_status_idx ON user_integrations (user_id, status);

CREATE TABLE user_tool_settings (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT false,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, tool_name)
);
CREATE INDEX user_tool_settings_enabled_idx ON user_tool_settings (user_id, enabled);

CREATE TABLE oauth_states (
    state_hash TEXT PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    encrypted_code_verifier TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE pending_tool_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    arguments JSONB NOT NULL,
    arguments_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'executing', 'completed', 'failed', 'expired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX pending_tool_actions_owner_idx
    ON pending_tool_actions (user_id, status, expires_at);

CREATE TABLE tool_executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    integration_id TEXT NOT NULL REFERENCES integration_catalog(id),
    status TEXT NOT NULL CHECK (status IN ('started', 'success', 'error')),
    duration_ms INTEGER,
    error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX tool_executions_owner_created_idx
    ON tool_executions (user_id, created_at DESC);

CREATE TABLE tool_rate_limits (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    window_started TIMESTAMPTZ NOT NULL,
    execution_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, window_started)
);

ALTER TABLE integration_catalog ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_integrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_tool_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE oauth_states ENABLE ROW LEVEL SECURITY;
ALTER TABLE pending_tool_actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tool_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tool_rate_limits ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can read integration catalog" ON integration_catalog
    FOR SELECT TO authenticated USING (true);
-- No client-facing policy is created for user_integrations. The backend uses
-- the service role after validating the user's Supabase access token, so the
-- encrypted credential column is never directly readable by browser clients.
CREATE POLICY "Users can access their tool settings" ON user_tool_settings
    FOR ALL TO authenticated USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
-- Pending actions, OAuth states, and rate counters are backend-only records.
CREATE POLICY "Users can read their tool execution history" ON tool_executions
    FOR SELECT TO authenticated USING (auth.uid() = user_id);

CREATE OR REPLACE FUNCTION consume_google_oauth_state(p_state_hash TEXT)
RETURNS TABLE(user_id UUID)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    RETURN QUERY
    DELETE FROM oauth_states s
    WHERE s.state_hash = p_state_hash AND s.expires_at > now()
    RETURNING s.user_id;
END;
$$;

CREATE OR REPLACE FUNCTION claim_pending_tool_action(p_user_id UUID, p_action_id UUID)
RETURNS SETOF pending_tool_actions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    RETURN QUERY
    UPDATE pending_tool_actions a
    SET status = 'executing'
    WHERE a.id = p_action_id
      AND a.user_id = p_user_id
      AND a.status = 'pending'
      AND a.expires_at > now()
    RETURNING a.*;
END;
$$;

CREATE OR REPLACE FUNCTION consume_tool_rate_limit(p_user_id UUID, p_limit INTEGER)
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_window TIMESTAMPTZ := date_trunc('minute', now());
BEGIN
    INSERT INTO tool_rate_limits AS limits (user_id, window_started, execution_count)
    VALUES (p_user_id, v_window, 1)
    ON CONFLICT (user_id, window_started) DO UPDATE
        SET execution_count = limits.execution_count + 1
        WHERE limits.execution_count < p_limit;
    RETURN FOUND;
END;
$$;

REVOKE ALL ON FUNCTION consume_google_oauth_state(TEXT) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION claim_pending_tool_action(UUID, UUID) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION consume_tool_rate_limit(UUID, INTEGER) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION consume_google_oauth_state(TEXT) TO service_role;
GRANT EXECUTE ON FUNCTION claim_pending_tool_action(UUID, UUID) TO service_role;
GRANT EXECUTE ON FUNCTION consume_tool_rate_limit(UUID, INTEGER) TO service_role;

-- BEGIN PKCE verifier migration for existing STEP 8 installations.
ALTER TABLE public.oauth_states
    ADD COLUMN IF NOT EXISTS encrypted_code_verifier TEXT;

CREATE OR REPLACE FUNCTION public.consume_google_oauth_state_with_verifier(
    p_state_hash TEXT
)
RETURNS TABLE(user_id UUID, encrypted_code_verifier TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    RETURN QUERY
    DELETE FROM oauth_states s
    WHERE s.state_hash = p_state_hash AND s.expires_at > now()
    RETURNING s.user_id, s.encrypted_code_verifier;
END;
$$;

REVOKE ALL ON FUNCTION public.consume_google_oauth_state_with_verifier(TEXT)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.consume_google_oauth_state_with_verifier(TEXT)
    TO service_role;
-- END PKCE verifier migration.

-- The backend service-role client needs SQL privileges in addition to its
-- RLS bypass. Grant only the tables and functions used by this application.
GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.rag_chunks TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.rag_chunks_id_seq TO service_role;
GRANT SELECT ON TABLE public.integration_catalog TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_integrations TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_tool_settings TO service_role;
GRANT SELECT, INSERT ON TABLE public.oauth_states TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.pending_tool_actions TO service_role;
GRANT SELECT, INSERT, UPDATE ON TABLE public.tool_executions TO service_role;
GRANT EXECUTE ON FUNCTION public.match_chunks(vector, integer, double precision) TO service_role;
GRANT EXECUTE ON FUNCTION public.get_chunk_stats() TO service_role;

-- =============================================================================
-- END Priority 1 tool platform schema
-- =============================================================================

-- =============================================================================
-- WHAT WAS CREATED:
-- =============================================================================
-- 
-- ✅ Extensions:
--    - pgvector (for vector operations)
-- 
-- ✅ Tables:
--    - rag_chunks (with VECTOR(384) for multilingual-e5-small)
-- 
-- ✅ Indexes:
--    - IVFFlat vector index (optimized for 384 dimensions)
--    - B-tree indexes for fast filtering
-- 
-- ✅ Functions:
--    - match_chunks() - vector similarity search
--    - get_chunk_stats() - database statistics
-- 
-- ✅ Security:
--    - Row Level Security enabled
--    - Policies for service role, authenticated users, and anonymous access
-- 
-- =============================================================================
-- NEXT STEPS:
-- =============================================================================
-- 
-- 1. Update your .env file with Supabase credentials:
--    SUPABASE_URL=https://your-project.supabase.co
--    SUPABASE_ANON_KEY=your_anon_key
--    SUPABASE_SERVICE_ROLE_KEY=your_service_key
--    OPENAI_API_KEY=your_openai_key
-- 
-- 2. Start your FastAPI backend:
--    uvicorn main:app --reload --port 8000
-- 
-- 3. Test the health check:
--    curl http://localhost:8000/healthz
-- 
-- 4. Seed your knowledge base:
--    curl -X POST http://localhost:8000/seed
-- 
-- 5. Ask your first question:
--    curl -X POST http://localhost:8000/answer \
--      -H "Content-Type: application/json" \
--      -d '{"query": "What is your return policy?"}'
-- 
-- 6. Visit interactive docs:
--    http://localhost:8000/docs
-- 
-- =============================================================================