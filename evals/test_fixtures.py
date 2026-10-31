"""The meeting fixtures and the scorer must agree: a model that returns exactly the
expected actions has to score 100% with no extras. Runs without a model."""

import os
import sys
from pathlib import Path

import pytest
import yaml

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.actions import Action
from evals.run_actions_eval import score

FIXTURES = sorted((Path(__file__).parent / "data" / "meetings").glob("*.yaml"))


def perfect_answer(gold):
    """An Action that satisfies one expected item."""
    words = " ".join(group[0] for group in gold.get("keywords", []))
    return Action(
        evidence="quoted sentence",
        type=gold["type"],
        issue_key=gold.get("issue_key"),
        target_status=gold.get("target_status"),
        assignee=gold.get("assignee"),
        summary=f"Do the {words} work" if words else None,
        blocker="waiting on someone" if gold["type"] == "flag_blocker" else None,
    )


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_perfect_answer_scores_full_marks(path):
    fx = yaml.safe_load(path.read_text(encoding="utf-8"))
    answer = [perfect_answer(g) for g in fx["expected"] if not g.get("optional")]
    found, missed, extras = score(fx["expected"], answer)
    assert missed == [] and extras == []


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixture_has_the_fields_the_benchmark_needs(path):
    fx = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert fx["kind"] in ("real", "synthetic")
    assert fx["meeting"] in ("planning", "standup")
    keys = {t["key"] for t in fx["tickets"]}
    for gold in fx["expected"]:
        if gold.get("issue_key"):
            assert gold["issue_key"] in keys, f"{gold['issue_key']} is expected but not in the fixture's tickets"
