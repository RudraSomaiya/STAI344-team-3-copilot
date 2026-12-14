import json

from dotenv import dotenv_values

from backend import find_accounts

USERS = [
    {"accountId": "id-nishi", "displayName": "Nishi Kasat", "accountType": "atlassian", "active": True},
    {"accountId": "id-arya1", "displayName": "Arya Yadav", "accountType": "atlassian", "active": True},
    {"accountId": "id-bot", "displayName": "Dakshya Bot", "accountType": "app", "active": True},
    {"accountId": "id-dakshya", "displayName": "Dakshya Hegde", "accountType": "atlassian", "active": True},
]


class Response:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def fake_get(url, params=None, auth=None, timeout=None):
    first = params["query"].lower()
    return Response([u for u in USERS if first in u["displayName"].lower()])


def env_file(tmp_path, extra=""):
    path = tmp_path / ".env"
    path.write_text("JIRA_URL=https://t.atlassian.net\nJIRA_USERNAME=me@x.com\nJIRA_API_TOKEN=tok\n" + extra)
    return path


def test_account_ids_are_found_and_saved_where_the_config_reads_them(tmp_path):
    path = env_file(tmp_path)
    said = []
    found = find_accounts.run(path, ["Nishi Kasat", "Dakshya Hegde", "Arya", "Rudra Somaiya"], get=fake_get, say=said.append)
    assert found == {"Nishi Kasat": "id-nishi", "Dakshya Hegde": "id-dakshya", "Arya": "id-arya1"}
    assert json.loads(dotenv_values(path)["JIRA_ROSTER_MAP"]) == found  # Dakshya's config reads this as JSON
    assert any("Rudra Somaiya" in line and "not matched" in line for line in said)  # not guessed


def test_an_existing_roster_line_is_replaced_not_repeated(tmp_path):
    path = env_file(tmp_path, "JIRA_ROSTER_MAP=\n")
    find_accounts.run(path, ["Nishi Kasat"], get=fake_get, say=lambda _: None)
    assert path.read_text().count("JIRA_ROSTER_MAP=") == 1
    assert "id-nishi" in path.read_text()


def test_two_people_with_the_same_first_name_are_not_guessed():
    twins = [{"accountId": "1", "displayName": "Arya Yadav"}, {"accountId": "2", "displayName": "Arya Rao"}]
    assert find_accounts.pick("Arya", twins) is None
    assert find_accounts.pick("Arya Rao", twins)["accountId"] == "2"


def test_missing_settings_and_failed_searches_are_explained(tmp_path):
    said = []
    assert find_accounts.run(tmp_path / ".env", ["Arya"], get=fake_get, say=said.append) == {}
    assert "JIRA_API_TOKEN" in said[0]

    def broken(*args, **kwargs):
        raise ConnectionError("offline")

    said = []
    assert find_accounts.run(env_file(tmp_path), ["Arya"], get=broken, say=said.append) == {}
    assert "search failed" in said[0]
