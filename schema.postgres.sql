-- Universitas Lite — PostgreSQL 16+ Reference Schema
-- Apache 2.0 | GESHA LLC (d/b/a Agints.com)
-- Open-standards sovereign LMS core: Courses, IMS QTI 3.0 items, xAPI/SCORM ledger, LTI 1.3 platforms.

CREATE TABLE IF NOT EXISTS courses (
    id              TEXT PRIMARY KEY,
    code            TEXT NOT NULL UNIQUE,
    title           TEXT NOT NULL,
    category        TEXT NOT NULL,
    summary         TEXT NOT NULL,
    estimated_mins  INTEGER NOT NULL DEFAULT 30,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS modules (
    id              TEXT PRIMARY KEY,
    course_id       TEXT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,
    title           TEXT NOT NULL,
    duration_mins   INTEGER NOT NULL DEFAULT 10,
    objectives_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    body_markdown   TEXT NOT NULL,
    UNIQUE (course_id, position)
);

CREATE TABLE IF NOT EXISTS quiz_items (
    id                TEXT PRIMARY KEY,
    course_id         TEXT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    qti_identifier    TEXT NOT NULL UNIQUE,
    title             TEXT NOT NULL,
    prompt            TEXT NOT NULL,
    choices_json      JSONB NOT NULL,
    correct_choice_id TEXT NOT NULL,
    max_score         DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS xapi_statements (
    id              TEXT PRIMARY KEY,
    course_id       TEXT REFERENCES courses(id) ON DELETE SET NULL,
    actor_name      TEXT NOT NULL,
    actor_mbox      TEXT NOT NULL,
    verb_id         TEXT NOT NULL,
    verb_display    TEXT NOT NULL,
    object_id       TEXT NOT NULL,
    object_name     TEXT NOT NULL,
    score_scaled    DOUBLE PRECISION,
    completion      BOOLEAN NOT NULL DEFAULT FALSE,
    success         BOOLEAN,
    standard_source TEXT NOT NULL DEFAULT 'xapi',
    statement_json  JSONB NOT NULL,
    stored_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_xapi_course_stored
    ON xapi_statements (course_id, stored_at DESC);

CREATE INDEX IF NOT EXISTS idx_xapi_actor_mbox
    ON xapi_statements (actor_mbox);

CREATE TABLE IF NOT EXISTS lti_platforms (
    id                  TEXT PRIMARY KEY,
    issuer              TEXT NOT NULL UNIQUE,
    client_id           TEXT NOT NULL,
    auth_login_url      TEXT NOT NULL,
    auth_token_url      TEXT NOT NULL,
    keyset_url          TEXT NOT NULL,
    deployment_id       TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
