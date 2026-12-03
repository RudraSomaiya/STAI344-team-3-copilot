"""Every prompt version must build, and v5 must receive the meeting type. Runs without a model."""

import os
import sys
from pathlib import Path

import pytest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.actions import build_messages

VERSIONS = sorted(p.stem.rsplit("_", 1)[1] for p in Path(__file__).parent.parent.glob("prompts/transcript_to_actions_v*.yaml"))
TICKETS = [{"key": "PM-1", "status": "To Do", "summary": "Build the review page", "assignee": "Nishi Kasat"}]


@pytest.mark.parametrize("version", VERSIONS)
def test_every_prompt_builds_with_or_without_meeting_type(version):
    for meeting_type in (None, "standup"):
        system = build_messages("notes", TICKETS, ["Nishi Kasat"], version, "2026-12-01", meeting_type)[0]["content"]
        assert "PM-1" in system and "{meeting_type}" not in system and "{tickets}" not in system


def test_v5_gets_the_meeting_type():
    system = build_messages("notes", TICKETS, ["Nishi Kasat"], "v5", "2026-12-01", "sprint_planning")[0]["content"]
    assert "Meeting type: sprint planning" in system
    assert "Meeting type: not given" in build_messages("notes", TICKETS, ["Nishi Kasat"], "v5")[0]["content"]
