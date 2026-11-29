from itertools import count

# Temporary in-memory storage. Resets when the server restarts.
# Dakshya's SQLite layer (D1) replaces this later; the routes only touch these dictionaries.
meetings_db = {}
actions_db = {}
results_db = {}  # action id -> result of applying it to Jira

meeting_ids = count(1)
action_ids = count(1)
