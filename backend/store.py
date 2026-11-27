from itertools import count

# Temporary in-memory storage. Resets when the server restarts.
# Dakshya's SQLite layer (D1) replaces this later.
meetings_db = {}
actions_db = {}

meeting_ids = count(1)
action_ids = count(1)
