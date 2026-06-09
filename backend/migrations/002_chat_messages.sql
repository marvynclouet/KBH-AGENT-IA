-- Migration 002 : table chat_messages pour la persistance des conversations

CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id VARCHAR NOT NULL,
    role VARCHAR NOT NULL,          -- user | assistant
    content TEXT NOT NULL,
    agent VARCHAR,                  -- commercial, drive, social, orchestrator
    intent VARCHAR,
    data JSONB,
    user_id VARCHAR,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON chat_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_created_at ON chat_messages(created_at DESC);
