import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import repo_settings  # noqa: E402

CONFIG = "repos: [me/a, me/b]\nsettings: {delete_branch_on_merge: true}\n"


@pytest.fixture
def github(monkeypatch):
    """Fake GitHub: repo -> settings. Records every PATCH."""
    state = {"me/a": {"delete_branch_on_merge": False, "private": False},
             "me/b": {"delete_branch_on_merge": True, "private": False}}
    patches = []

    def gh_api(*args, body=None):
        repo = args[-1].removeprefix("repos/")
        if repo not in state:
            raise repo_settings.SettingsError("HTTP 404")
        if body is not None:
            patches.append((repo, body))
            state[repo].update(body)
        return dict(state[repo])

    monkeypatch.setattr(repo_settings, "gh_api", gh_api)
    return state, patches


def run(tmp_path, *args, config=CONFIG):
    path = tmp_path / "settings.yml"
    path.write_text(config)
    return repo_settings.main(list(args), config=path)


def test_default_only_reports(tmp_path, github, capsys):
    assert run(tmp_path) == 1
    assert github[1] == []
    assert "delete_branch_on_merge: false -> true" in capsys.readouterr().out


def test_apply_changes_only_what_differs_then_matches(tmp_path, github):
    assert run(tmp_path, "--apply") == 0
    assert github[1] == [("me/a", {"delete_branch_on_merge": True})]
    assert run(tmp_path) == 0


def test_repo_filter_refuses_unlisted_repo(tmp_path, github):
    assert run(tmp_path, "--repo", "me/b") == 0
    assert run(tmp_path, "--apply", "--repo", "me/other") == 2
    assert github[1] == []


def test_one_failing_repo_does_not_stop_the_rest(tmp_path, github):
    config = CONFIG.replace("me/a,", "me/gone, me/a,")
    assert run(tmp_path, "--apply", config=config) == 2
    assert [repo for repo, _ in github[1]] == ["me/a"]


def test_missing_admin_rights_is_an_error(tmp_path, github):
    del github[0]["me/a"]["delete_branch_on_merge"]
    assert run(tmp_path, "--apply") == 2
    assert github[1] == []


def test_change_that_does_not_stick_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(repo_settings, "gh_api", lambda *a, body=None: {"delete_branch_on_merge": False})
    assert run(tmp_path, "--apply") == 2


@pytest.mark.parametrize("bad", [
    "repos: [me/a]\nsettings: {private: true}\n",
    "repos: [me/a]\nsettings: {delete_branch_on_merge: 'yes'}\n",
    "repos: [a]\nsettings: {delete_branch_on_merge: true}\n",
    "repos: []\nsettings: {delete_branch_on_merge: true}\n",
    "",
])
def test_bad_config_is_refused(tmp_path, github, bad):
    assert run(tmp_path, "--apply", config=bad) == 2
    assert github[1] == []


def test_shipped_config_is_valid():
    repo_settings.load_config(repo_settings.CONFIG)


CHECKS = "repos: [me/a]\nsettings: {delete_branch_on_merge: true}\nrequired_checks: {me/c: [drift]}\n"


@pytest.fixture
def rulesets(monkeypatch):
    """Fake GitHub for me/c, which already has someone else's ruleset. Records every write."""
    state = {1: {"id": 1, "name": "main", "rules": [{"type": "deletion"}], "bypass_actors": []}}
    writes = []

    def gh_api(*args, body=None):
        url = args[-1].split("?")[0]
        if url == "repos/me/a":
            return {"delete_branch_on_merge": True}
        assert url.startswith("repos/me/c/rulesets")
        tail = url.removeprefix("repos/me/c/rulesets").strip("/")
        if body is not None:
            writes.append((args[1], tail))
            id = int(tail) if tail else 2
            state[id] = json.loads(json.dumps({**body, "id": id, "source": "me/c"}))
            return state[id]
        if tail:
            return json.loads(json.dumps(state[int(tail)]))
        return [{"id": r["id"], "name": r["name"]} for r in state.values()]

    monkeypatch.setattr(repo_settings, "gh_api", gh_api)
    return state, writes


def test_required_checks_only_reported_by_default(tmp_path, rulesets, capsys):
    assert run(tmp_path, config=CHECKS) == 1
    assert rulesets[1] == []
    assert "no ruleset yet" in capsys.readouterr().out


def test_required_checks_applied_once_beside_other_rulesets(tmp_path, rulesets):
    state, writes = rulesets
    assert run(tmp_path, "--apply", config=CHECKS) == 0
    assert run(tmp_path, "--apply", config=CHECKS) == 0
    assert writes == [("POST", "")]
    assert state[1]["rules"] == [{"type": "deletion"}]
    assert state[2]["rules"][0]["parameters"]["required_status_checks"][0]["context"] == "drift"


@pytest.mark.parametrize("edit", [
    {"enforcement": "disabled"},
    {"bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]},
    {"rules": []},
])
def test_hand_edited_ruleset_is_found_and_restored(tmp_path, rulesets, edit):
    state, writes = rulesets
    assert run(tmp_path, "--apply", config=CHECKS) == 0
    state[2].update(edit)
    assert run(tmp_path, config=CHECKS) == 1
    assert run(tmp_path, "--apply", config=CHECKS) == 0
    assert writes == [("POST", ""), ("PUT", "2")]
    assert run(tmp_path, config=CHECKS) == 0


@pytest.mark.parametrize("bad", ["[me/c]", "{c: [drift]}", "{me/c: drift}", "{me/c: []}", "{me/c: [1]}"])
def test_bad_required_checks_are_refused(tmp_path, rulesets, bad):
    assert run(tmp_path, "--apply", config=CHECKS.replace("{me/c: [drift]}", bad)) == 2
    assert rulesets[1] == []
