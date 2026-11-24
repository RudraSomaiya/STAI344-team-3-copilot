from itertools import count

# Temporary in-memory storage. Resets when the server restarts.
meetings_db = {}
actions_db = {}

meeting_ids = count(1)
action_ids = count(1)