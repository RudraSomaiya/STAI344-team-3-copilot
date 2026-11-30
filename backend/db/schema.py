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

CREATE_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_actions_meeting_id ON actions(meeting_id);
CREATE INDEX IF NOT EXISTS idx_actions_state ON actions(state);
CREATE INDEX IF NOT EXISTS idx_meetings_created_at ON meetings(created_at DESC);
"""

ALL_SCHEMA_STATEMENTS = [
    CREATE_MEETINGS_TABLE,
    CREATE_ACTIONS_TABLE,
    CREATE_RESULTS_TABLE,
    CREATE_INDEXES,
]
