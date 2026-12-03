PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tool_versions (
    name          TEXT NOT NULL,
    version       TEXT NOT NULL,
    digest        TEXT NOT NULL,
    manifest_json TEXT NOT NULL,
    owner         TEXT NOT NULL,
    status        TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    PRIMARY KEY (name, version)
);

CREATE TABLE IF NOT EXISTS evidence (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL,
    name            TEXT NOT NULL,
    version         TEXT NOT NULL,
    manifest_digest TEXT NOT NULL,
    suite_revision  TEXT,
    policy_revision TEXT,
    status          TEXT NOT NULL,
    details_json    TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS evidence_lookup ON evidence (name, version, kind, created_at);

CREATE TABLE IF NOT EXISTS approvals (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    version     TEXT NOT NULL,
    evidence_id TEXT,
    actor       TEXT NOT NULL,
    decision    TEXT NOT NULL,
    reason      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS approvals_lookup ON approvals (name, version, created_at);

CREATE TABLE IF NOT EXISTS active_pointers (
    name       TEXT PRIMARY KEY,
    version    TEXT NOT NULL,
    generation INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transitions (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    old_version    TEXT,
    new_version    TEXT NOT NULL,
    old_generation INTEGER NOT NULL,
    new_generation INTEGER NOT NULL,
    actor          TEXT NOT NULL,
    reason         TEXT NOT NULL,
    evidence_id    TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS invocation_attempts (
    request_id        TEXT PRIMARY KEY,
    occurred_at       TEXT NOT NULL,
    principal         TEXT NOT NULL,
    tool              TEXT NOT NULL,
    requested_version TEXT,
    resolved_version  TEXT,
    generation        INTEGER,
    input_hash        TEXT NOT NULL,
    dispatch_status   TEXT NOT NULL,
    outcome           TEXT,
    verdict           TEXT,
    latency_ms        REAL,
    correlation_id    TEXT
);

CREATE INDEX IF NOT EXISTS attempts_tool ON invocation_attempts (tool, occurred_at);

CREATE TABLE IF NOT EXISTS drift_findings (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    version     TEXT NOT NULL,
    generation  INTEGER,
    kind        TEXT NOT NULL,
    detail      TEXT NOT NULL,
    evidence_id TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS drift_lookup ON drift_findings (name, created_at);
