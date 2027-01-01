PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS documents(
    slug TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    access TEXT NOT NULL CHECK(access IN ('reader','reviewer')),
    current_revision INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS revisions(
    slug TEXT NOT NULL REFERENCES documents(slug),
    revision INTEGER NOT NULL CHECK(revision>0),
    sha256 TEXT NOT NULL,
    media_type TEXT NOT NULL,
    normalized TEXT NOT NULL,
    stored_in TEXT NOT NULL CHECK(stored_in IN ('disk','r2')),
    created_at INTEGER NOT NULL,
    PRIMARY KEY(slug,revision)
) STRICT;
CREATE TABLE IF NOT EXISTS fragments(
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL,
    revision INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    heading TEXT NOT NULL,
    start_char INTEGER NOT NULL,
    end_char INTEGER NOT NULL,
    body TEXT NOT NULL,
    excluded INTEGER NOT NULL CHECK(excluded IN (0,1)),
    embedding BLOB,
    model TEXT,
    UNIQUE(slug,revision,ordinal),
    FOREIGN KEY(slug,revision) REFERENCES revisions(slug,revision),
    CHECK(end_char>start_char AND start_char>=0)
) STRICT;
CREATE INDEX IF NOT EXISTS visible ON fragments(slug,revision,excluded);
CREATE TABLE IF NOT EXISTS traces(
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    access TEXT NOT NULL CHECK(access IN ('reader','reviewer')),
    created_at INTEGER NOT NULL,
    status TEXT NOT NULL,
    search TEXT NOT NULL,
    selector TEXT NOT NULL,
    elapsed_ms REAL NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    reserved_tokens INTEGER NOT NULL DEFAULT 0,
    question TEXT NOT NULL,
    response TEXT
) STRICT;
CREATE INDEX IF NOT EXISTS trace_history ON traces(session_id,access,created_at);
CREATE TABLE IF NOT EXISTS requests(
    id TEXT PRIMARY KEY,
    creator TEXT NOT NULL,
    fragment_id TEXT NOT NULL REFERENCES fragments(id),
    note TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
    created_at INTEGER NOT NULL,
    decided_at INTEGER,
    reviewed_by TEXT,
    UNIQUE(creator,fragment_id,note)
) STRICT;
CREATE TABLE IF NOT EXISTS sessions(
    sid TEXT PRIMARY KEY,
    access TEXT NOT NULL CHECK(access IN ('reader','reviewer')),
    csrf TEXT NOT NULL,
    expires_at INTEGER NOT NULL
) STRICT;
PRAGMA user_version=1;
