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
