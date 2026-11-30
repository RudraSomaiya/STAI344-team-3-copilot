from backend import setup_env


def fill(tmp_path, answers, existing=None):
    env, template = tmp_path / ".env", tmp_path / ".env.example"
    template.write_text("# comment\nGROQ_API_KEY=\nJIRA_URL=\nJIRA_USERNAME=\nJIRA_API_TOKEN=\nJIRA_ALLOWLISTED_PROJECTS=TEST\n")
    if existing:
        env.write_text(existing)
    given = iter(answers)
    said = []
    missing = setup_env.run(env, template, ask=lambda _: next(given), ask_secret=lambda _: next(given),
                            say=said.append)
    return env.read_text().splitlines(), missing, said


def test_values_are_written_and_the_modes_are_switched_on(tmp_path):
    lines, missing, _ = fill(tmp_path, ["gsk_secret", "https://team.atlassian.net", "me@x.com", "tok_secret"])
    assert missing == []
    for expected in ("GROQ_API_KEY=gsk_secret", "JIRA_URL=https://team.atlassian.net",
                     "JIRA_USERNAME=me@x.com", "JIRA_API_TOKEN=tok_secret", "AI_MODE=real", "JIRA_MODE=real"):
        assert expected in lines
    assert "# comment" in lines and "JIRA_ALLOWLISTED_PROJECTS=TEST" in lines  # the rest is kept


def test_a_pasted_board_address_becomes_the_site_address(tmp_path):
    lines, _, _ = fill(tmp_path, ["k", "team.atlassian.net/jira/software/projects/TEST/boards/1", "me@x.com", "t"])
    assert "JIRA_URL=https://team.atlassian.net" in lines


def test_enter_keeps_what_is_already_set(tmp_path):
    existing = "GROQ_API_KEY=old_key\nJIRA_URL=https://old.atlassian.net\nJIRA_USERNAME=old@x.com\nJIRA_API_TOKEN=old_tok\n"
    lines, missing, _ = fill(tmp_path, ["", "", "new@x.com", ""], existing)
    assert "GROQ_API_KEY=old_key" in lines and "JIRA_API_TOKEN=old_tok" in lines
    assert "JIRA_USERNAME=new@x.com" in lines
    assert missing == []


def test_empty_answers_are_reported_as_missing(tmp_path):
    _, missing, said = fill(tmp_path, ["", "", "", ""])
    assert missing == ["GROQ_API_KEY", "JIRA_URL", "JIRA_USERNAME", "JIRA_API_TOKEN"]
    assert any("EMPTY" in line for line in said)


def test_secrets_are_never_printed(tmp_path):
    _, _, said = fill(tmp_path, ["gsk_secret", "https://team.atlassian.net", "me@x.com", "tok_secret"])
    printed = "\n".join(said)
    assert "gsk_secret" not in printed and "tok_secret" not in printed
