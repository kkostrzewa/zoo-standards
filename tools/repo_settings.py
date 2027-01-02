#!/usr/bin/env python3
"""repo_settings: compare GitHub repo settings with settings.yml, or apply them.

    python3 tools/repo_settings.py                        # show differences only
    python3 tools/repo_settings.py --apply                # make the changes
    python3 tools/repo_settings.py --repo OWNER/NAME      # just one listed repo

Required checks are kept in one ruleset per repo, named as in RULESET below.
Other rulesets and branch protection are never changed.

Uses your own gh login, which needs admin rights on each repo. Needs PyYAML
(pip install -r sync/requirements.txt).

Exit codes: 0 everything matches (or was applied), 1 differences found, 2 error.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parent.parent / "settings.yml"

# On/off settings this script may change. The same API call can also rename,
# archive or publish a repo, so anything not listed here is refused.
ALLOWED = {
    "allow_auto_merge",
    "allow_merge_commit",
    "allow_rebase_merge",
    "allow_squash_merge",
    "allow_update_branch",
    "delete_branch_on_merge",
}

RULESET = "zoo-standards required checks"
GITHUB_ACTIONS = 15368  # app ID: only a check reported by GitHub Actions counts


class SettingsError(Exception):
    pass


def load_config(path: Path) -> tuple[list[str], dict[str, bool], dict[str, list[str]]]:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    repos, settings = cfg.get("repos") or [], cfg.get("settings") or {}
    if not repos or not settings:
        raise SettingsError(f"{path.name}: needs at least one repo and one setting")
    checks = cfg.get("required_checks") or {}
    if not isinstance(checks, dict):
        raise SettingsError(f"{path.name}: required_checks must map OWNER/NAME to a list of checks")
    for repo in [*repos, *checks]:
        if not isinstance(repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise SettingsError(f"{path.name}: {repo!r} is not OWNER/NAME")
    for key, value in settings.items():
        if key not in ALLOWED:
            raise SettingsError(f"{path.name}: {key!r} is not a setting this script manages")
        if not isinstance(value, bool):
            raise SettingsError(f"{path.name}: {key} must be true or false")
    for repo, names in checks.items():
        if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
            raise SettingsError(f"{path.name}: required_checks for {repo} must be a list of check names")
    return repos, settings, checks


def gh_api(*args: str, body: dict | None = None) -> dict | list:
    cmd = ["gh", "api", *args]
    if body is not None:
        cmd += ["--input", "-"]
    try:
        r = subprocess.run(cmd, input=None if body is None else json.dumps(body),
                           capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        raise SettingsError("the GitHub CLI (gh) isn't installed") from None
    if r.returncode != 0:
        raise SettingsError(r.stderr.strip() or f"gh exited with {r.returncode}")
    return json.loads(r.stdout)


def differences(current: dict, wanted: dict[str, bool]) -> dict[str, bool]:
    hidden = [k for k in wanted if k not in current]
    if hidden:
        raise SettingsError(f"GitHub didn't return {', '.join(hidden)}; do you have admin rights?")
    return {k: v for k, v in wanted.items() if current[k] != v}


def ruleset(checks: list[str]) -> dict:
    return {
        "name": RULESET,
        "target": "branch",
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": [{
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": False,  # PRs needn't be up to date
                "required_status_checks": [{"context": c, "integration_id": GITHUB_ACTIONS}
                                           for c in sorted(set(checks))],
            },
        }],
    }


def covers(actual, wanted) -> bool:
    """True if actual has everything in wanted. Extra keys GitHub adds are fine; extra list items aren't."""
    if isinstance(wanted, dict):
        return isinstance(actual, dict) and all(k in actual and covers(actual[k], v) for k, v in wanted.items())
    if isinstance(wanted, list):
        return isinstance(actual, list) and len(actual) == len(wanted) and all(map(covers, actual, wanted))
    return actual == wanted


def find_ruleset(repo: str) -> dict | None:
    """Return our ruleset in full, or None. The list call leaves out the rules."""
    listed = gh_api(f"repos/{repo}/rulesets?includes_parents=false&per_page=100")
    ids = [r["id"] for r in listed if r["name"] == RULESET]
    if len(ids) > 1:
        raise SettingsError(f"more than one ruleset is named {RULESET!r}; delete the extras")
    if not ids:
        return None
    found = gh_api(f"repos/{repo}/rulesets/{ids[0]}")
    for rule in found.get("rules", []):
        if rule["type"] == "required_status_checks":
            rule["parameters"]["required_status_checks"].sort(key=lambda c: c["context"])
    return found


def process_checks(repo: str, checks: list[str], apply: bool) -> bool:
    """Same as process, for the required checks."""
    wanted = ruleset(checks)
    current = find_ruleset(repo)
    if current and "bypass_actors" not in current:
        raise SettingsError("GitHub didn't return bypass_actors; do you have admin rights?")
    label = f"{repo} required checks: {', '.join(sorted(set(checks)))}"
    if current and covers(current, wanted):
        print(f"ok       {label}")
        return True
    if apply:
        if current:
            gh_api("-X", "PUT", f"repos/{repo}/rulesets/{current['id']}", body=wanted)
        else:
            gh_api("-X", "POST", f"repos/{repo}/rulesets", body=wanted)
        if not covers(find_ruleset(repo), wanted):
            raise SettingsError("GitHub accepted the ruleset but it doesn't match")
    print(f"{'changed ' if apply else 'differs '} {label}")
    print(f"           {'ruleset was changed by hand or is out of date' if current else 'no ruleset yet'}")
    return apply


def process(repo: str, wanted: dict[str, bool], apply: bool) -> bool:
    """Return True if the repo matches settings.yml when done."""
    current = gh_api(f"repos/{repo}")
    changes = differences(current, wanted)
    if not changes:
        print(f"ok       {repo}")
        return True
    if apply:
        after = gh_api("-X", "PATCH", f"repos/{repo}", body=changes)
        if left := differences(after, wanted):
            raise SettingsError(f"GitHub accepted the change but didn't apply {', '.join(left)}")
    print(f"{'changed ' if apply else 'differs '} {repo}")
    for key, value in changes.items():
        print(f"           {key}: {json.dumps(current[key])} -> {json.dumps(value)}")
    return apply


def main(argv: list[str] | None = None, config: Path = CONFIG) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="make the changes instead of only showing them")
    ap.add_argument("--repo", action="append", help="only this repo, which must be listed (repeatable)")
    args = ap.parse_args(argv)

    try:
        repos, wanted, checks = load_config(config)
        listed = list(dict.fromkeys([*repos, *checks]))
        if unlisted := set(args.repo or []) - set(listed):
            raise SettingsError(f"not listed in {config.name}: {', '.join(sorted(unlisted))}")
    except SettingsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    failed = pending = False
    for repo in args.repo or listed:
        try:
            if repo in repos:
                pending |= not process(repo, wanted, args.apply)
            if repo in checks:
                pending |= not process_checks(repo, checks[repo], args.apply)
        except SettingsError as e:
            print(f"ERROR    {repo}: {e}", file=sys.stderr)
            failed = True
    if pending:
        print("\nNothing was changed. Run again with --apply to make these changes.")
    return 2 if failed else 1 if pending else 0


if __name__ == "__main__":
    sys.exit(main())
