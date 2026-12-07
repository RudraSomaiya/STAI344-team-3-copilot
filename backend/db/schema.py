"""SQLite Database Schema Definitions (PRD §9.5).

Defines relational tables for:
- meetings: submitted transcripts and analysis lifecycle state
- actions: proposed Jira actions, review states, and validation problems
- results: execution outcomes, Jira ticket links, and idempotency records
"""

CREATE_MEETINGS_TABLE = """
CREATE TABLE IF NOT EXISTS meetings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    meeting_date TEXT NOT NULL,
    project_key TEXT NOT NULL,
    transcript TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('processing', 'ready', 'applied', 'failed')),
    model TEXT,
    created_at TEXT NOT NULL,
    error TEXT,
    meeting_type TEXT NOT NULL DEFAULT 'standup',
    source TEXT NOT NULL DEFAULT 'manual',
    source_note_id TEXT
);
"""

# Idempotent upgrades for existing v1.0 databases (PRD 1.1 meeting fields; Arya A2).
MEETING_V11_COLUMNS = (
    ("meeting_type", "TEXT NOT NULL DEFAULT 'standup'"),
    ("source", "TEXT NOT NULL DEFAULT 'manual'"),
    ("source_note_id", "TEXT"),
)

CREATE_ACTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS actions (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL,
    evidence TEXT NOT NULL,
    type TEXT NOT NULL CHECK(type IN ('create', 'update', 'transition', 'flag_blocker')),
    issue_key TEXT,
    summary TEXT,
    description TEXT,
    assignee TEXT,
    target_status TEXT CHECK(target_status IS NULL OR target_status IN ('To Do', 'In Progress', 'In Review', 'Done')),
    blocker TEXT,
    state TEXT NOT NULL CHECK(state IN ('pending', 'approved', 'rejected', 'applied', 'failed')),
    problem_reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);
"""

CREATE_RESULTS_TABLE = """
CREATE TABLE IF NOT EXISTS results (
    action_id TEXT PRIMARY KEY,
    outcome TEXT NOT NULL CHECK(outcome IN ('success', 'failed')),
    jira_key TEXT,
    jira_url TEXT,
    safe_error_code TEXT,
    applied_at TEXT NOT NULL,
    details TEXT,
    FOREIGN KEY (action_id) REFERENCES actions(id) ON DELETE CASCADE
);
"""

CREATE_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_actions_meeting_id ON actions(meeting_id);
CREATE INDEX IF NOT EXISTS idx_actions_state ON actions(state);
CREATE INDEX IF NOT EXISTS idx_meetings_created_at ON meetings(created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_teams_posts_meeting_channel
    ON teams_posts(meeting_id, channel_id);
"""

# Minimal PRD 1.1 tables Arya's Teams routes need (Dakshya can extend crypto/Wispr later).
CREATE_INTEGRATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS integrations (
    provider TEXT PRIMARY KEY,
    access_token_enc TEXT,
    refresh_token_enc TEXT,
    expires_at TEXT,
    account_label TEXT,
    updated_at TEXT NOT NULL
);
"""

CREATE_PROJECT_TEAMS_CHANNELS_TABLE = """
CREATE TABLE IF NOT EXISTS project_teams_channels (
    project_key TEXT PRIMARY KEY,
    team_id TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    team_name TEXT,
    channel_name TEXT,
    updated_at TEXT NOT NULL
);
"""

CREATE_TEAMS_POSTS_TABLE = """
CREATE TABLE IF NOT EXISTS teams_posts (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL,
    team_id TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    message_id TEXT,
    web_url TEXT,
    posted_by TEXT,
    posted_at TEXT NOT NULL,
    safe_error_code TEXT,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);
"""

ALL_SCHEMA_STATEMENTS = [
    CREATE_MEETINGS_TABLE,
    CREATE_ACTIONS_TABLE,
    CREATE_RESULTS_TABLE,
    CREATE_INTEGRATIONS_TABLE,
    CREATE_PROJECT_TEAMS_CHANNELS_TABLE,
    CREATE_TEAMS_POSTS_TABLE,
    CREATE_INDEXES,
]
