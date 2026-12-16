"""SQLite Database Schema Definitions (PRD v1.1 §9.5).

Defines relational tables for:
- meetings: submitted transcripts, meeting type, import source, and lifecycle state
- actions: proposed Jira actions, review states, and validation problems
- results: execution outcomes, Jira ticket links, and idempotency records
- teams_posts: Microsoft Teams minutes posts and per-channel idempotency records
- integrations: encrypted Wispr Flow / Microsoft Teams connection state
- project_teams_channels: default Teams team and channel saved per project
"""

CREATE_MEETINGS_TABLE = """
CREATE TABLE IF NOT EXISTS meetings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    meeting_type TEXT NOT NULL DEFAULT 'other' CHECK(meeting_type IN ('standup', 'sprint_planning', 'sprint_review', 'retrospective', 'other')),
    meeting_date TEXT NOT NULL,
    project_key TEXT NOT NULL,
    transcript TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual' CHECK(source IN ('wispr_flow', 'manual')),
    source_note_id TEXT,
    status TEXT NOT NULL CHECK(status IN ('processing', 'ready', 'applied', 'failed')),
    model TEXT,
    created_at TEXT NOT NULL,
    error TEXT
);
"""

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
    status TEXT NOT NULL DEFAULT 'sent' CHECK(status IN ('sending', 'sent', 'unconfirmed', 'failed')),
    safe_error_code TEXT,
    details TEXT,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE,
    UNIQUE(meeting_id, channel_id)
);
"""

CREATE_TEAMS_CHANNELS_TABLE = """
CREATE TABLE IF NOT EXISTS teams_channels (
    channel_id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL,
    team_name TEXT NOT NULL,
    channel_name TEXT NOT NULL,
    encrypted_webhook_url TEXT NOT NULL,
    added_by TEXT,
    added_at TEXT NOT NULL
);
"""

CREATE_INTEGRATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS integrations (
    service TEXT PRIMARY KEY CHECK(service IN ('wispr_flow', 'microsoft')),
    connected_account TEXT,
    encrypted_tokens TEXT,
    expires_at TEXT,
    updated_at TEXT NOT NULL
);
"""

CREATE_PROJECT_TEAMS_CHANNELS_TABLE = """
CREATE TABLE IF NOT EXISTS project_teams_channels (
    project_key TEXT PRIMARY KEY,
    team_id TEXT NOT NULL,
    team_name TEXT,
    channel_id TEXT NOT NULL,
    channel_name TEXT,
    updated_at TEXT NOT NULL
);
"""

# Backward-compatible v1.0 -> v1.1 column additions for existing databases
MEETINGS_MIGRATION_COLUMNS = [
    ("meeting_type", "TEXT NOT NULL DEFAULT 'other' CHECK(meeting_type IN ('standup', 'sprint_planning', 'sprint_review', 'retrospective', 'other'))"),
    ("source", "TEXT NOT NULL DEFAULT 'manual' CHECK(source IN ('wispr_flow', 'manual'))"),
    ("source_note_id", "TEXT"),
]

TEAMS_POSTS_MIGRATION_COLUMNS = [
    ("status", "TEXT NOT NULL DEFAULT 'sent'"),
]

CREATE_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_actions_meeting_id ON actions(meeting_id);
CREATE INDEX IF NOT EXISTS idx_actions_state ON actions(state);
CREATE INDEX IF NOT EXISTS idx_meetings_created_at ON meetings(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_meetings_source_note_id ON meetings(source_note_id);
CREATE INDEX IF NOT EXISTS idx_teams_posts_meeting_id ON teams_posts(meeting_id);
"""

TABLE_SCHEMA_STATEMENTS = [
    CREATE_MEETINGS_TABLE,
    CREATE_ACTIONS_TABLE,
    CREATE_RESULTS_TABLE,
    CREATE_TEAMS_POSTS_TABLE,
    CREATE_TEAMS_CHANNELS_TABLE,
    CREATE_INTEGRATIONS_TABLE,
    CREATE_PROJECT_TEAMS_CHANNELS_TABLE,
]

ALL_SCHEMA_STATEMENTS = [
    *TABLE_SCHEMA_STATEMENTS,
    CREATE_INDEXES,
]
