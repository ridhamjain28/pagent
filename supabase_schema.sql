-- pagent (Private Agent) PostgreSQL Schema for Supabase
-- Run this in Supabase SQL Editor if you want to inspect/pre-create tables manually.
-- The backend also auto-creates all tables on startup when DATABASE_URL is set.

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    tutorial_completed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT '',
    bio TEXT NOT NULL DEFAULT '',
    skills TEXT NOT NULL DEFAULT '[]',
    interests TEXT NOT NULL DEFAULT '[]',
    projects TEXT NOT NULL DEFAULT '[]',
    voice_style TEXT NOT NULL DEFAULT '',
    subreddits TEXT NOT NULL DEFAULT '[]',
    hn_queries TEXT NOT NULL DEFAULT '[]',
    github_queries TEXT NOT NULL DEFAULT '[]',
    rss_feeds TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    external_id TEXT,
    platform TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    url TEXT,
    author_name TEXT,
    author_handle TEXT,
    score INTEGER NOT NULL DEFAULT 0,
    relevance_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    relevance_reason TEXT NOT NULL DEFAULT '',
    context_brief TEXT NOT NULL DEFAULT '',
    topics TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'new',
    published_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, platform, external_id)
);

CREATE TABLE IF NOT EXISTS people (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    handle TEXT,
    platform TEXT NOT NULL DEFAULT 'other',
    profile_url TEXT,
    role_or_bio TEXT NOT NULL DEFAULT '',
    relevance_reason TEXT NOT NULL DEFAULT '',
    context_brief TEXT NOT NULL DEFAULT '',
    shared_interests TEXT NOT NULL DEFAULT '[]',
    stage TEXT NOT NULL DEFAULT 'discovered',
    topics TEXT NOT NULL DEFAULT '[]',
    last_interaction_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE,
    person_id INTEGER REFERENCES people(id) ON DELETE SET NULL,
    platform TEXT NOT NULL,
    draft_type TEXT NOT NULL DEFAULT 'reply',
    content TEXT NOT NULL,
    tone TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interactions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    interaction_type TEXT NOT NULL,
    content TEXT NOT NULL,
    conversation_id INTEGER REFERENCES conversations(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS branding_ideas (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    title TEXT NOT NULL,
    hook TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    topics TEXT NOT NULL DEFAULT '[]',
    grounded_in TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'idea',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS swarm_runs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'running',
    started_at TEXT NOT NULL,
    finished_at TEXT,
    summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS agent_steps (
    id SERIAL PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES swarm_runs(id) ON DELETE CASCADE,
    agent_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'completed',
    output_count INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '{}',
    started_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS feedback_memory (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    draft_id INTEGER REFERENCES drafts(id) ON DELETE SET NULL,
    platform TEXT NOT NULL,
    action TEXT NOT NULL,
    was_edited INTEGER NOT NULL DEFAULT 0,
    feedback_note TEXT NOT NULL DEFAULT '',
    draft_content TEXT NOT NULL DEFAULT '',
    topics TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_keys (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferred_provider TEXT NOT NULL DEFAULT 'auto',
    preferred_model TEXT NOT NULL DEFAULT '',
    openrouter_api_key_enc TEXT NOT NULL DEFAULT '',
    gemini_api_key_enc TEXT NOT NULL DEFAULT '',
    openai_api_key_enc TEXT NOT NULL DEFAULT '',
    anthropic_api_key_enc TEXT NOT NULL DEFAULT '',
    gnews_api_key_enc TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
