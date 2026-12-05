import json
import sys
from pathlib import Path

import tomlkit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))
import zoo_sync  # noqa: E402

STANDARDS = Path(__file__).resolve().parent.parent


def make_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def sync(repo, mode="sync"):
    return zoo_sync.main(["--repo", str(repo), "--standards", str(STANDARDS), "--mode", mode])


def test_onboard_rust_repo_seeds_and_detects_stack(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": "[package]\nname='x'\n"})
    assert sync(repo, "onboard") == 0
    assert "rust" in (repo / ".standards/zoo.yml").read_text()
    assert (repo / "rustfmt.toml").read_text().startswith(zoo_sync.GENERATED_PREFIX)
    assert (repo / ".github/PULL_REQUEST_TEMPLATE.md").exists()
    assert (repo / ".github/instructions/zoo-rust.instructions.md").exists()
    assert not (repo / "build/zoo.props").exists()  # dotnet-only
    assert sync(repo, "check") == 0


def test_copy_once_is_not_recreated_by_plain_sync(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": ""})
    sync(repo, "onboard")
    (repo / "README.md").unlink()
    sync(repo, "sync")
    assert not (repo / "README.md").exists()


def test_concat_keeps_local_tail_and_updates_block(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": ""})
    sync(repo, "onboard")
    ec = repo / ".editorconfig"
    ec.write_text(ec.read_text() + "\n[*.rs]\nindent_size = 2\n")
    assert sync(repo, "check") == 0  # local tail edits are allowed
    sync(repo, "sync")
    text = ec.read_text()
    assert text.rstrip().endswith("[*.rs]\nindent_size = 2")
    assert text.count(zoo_sync.END_PREFIX) == 1


def test_concat_migrates_legacy_editorconfig_below_marker(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": "", ".editorconfig": "root = true\n\n[*]\nindent_size = 3\n"})
    sync(repo, "onboard")
    block, tail = zoo_sync.split_concat((repo / ".editorconfig").read_text())
    assert "indent_size = 3" in tail and "root" not in tail
    assert block.count("root = true") == 1


def test_hand_edit_above_marker_is_drift(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": ""})
    sync(repo, "onboard")
    ec = repo / ".editorconfig"
    ec.write_text(ec.read_text().replace("indent_size = 4", "indent_size = 8", 1))
    assert sync(repo, "check") == 1


def test_toml_merge_local_wins_and_tables_merge(tmp_path):
    repo = make_repo(tmp_path, {
        "Cargo.toml": "",
        ".standards/local/rustfmt.toml": "max_width = 120\n",
    })
    sync(repo, "onboard")
    doc = tomlkit.parse((repo / "rustfmt.toml").read_text())
    assert doc["max_width"] == 120
    assert doc["edition"] == "2021"


def test_deep_merge_nested_tables():
    base = tomlkit.parse("[a]\nx = 1\ny = 2\n")
    zoo_sync.deep_merge(base, tomlkit.parse("[a]\ny = 3\nz = 4\n"))
    assert dict(base["a"]) == {"x": 1, "y": 3, "z": 4}


def test_onboard_moves_legacy_rustfmt_to_local(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": "", "rustfmt.toml": "# ours\nhard_tabs = true\n"})
    sync(repo, "onboard")
    assert (repo / ".standards/local/rustfmt.toml").read_text() == "# ours\nhard_tabs = true\n"
    assert tomlkit.parse((repo / "rustfmt.toml").read_text())["hard_tabs"] is True


def test_local_override_changed_without_resync_is_drift(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": ""})
    sync(repo, "onboard")
    (repo / ".standards/local").mkdir(parents=True, exist_ok=True)
    (repo / ".standards/local/clippy.toml").write_text("too-many-arguments-threshold = 9\n")
    assert sync(repo, "check") == 1
    sync(repo, "sync")
    assert sync(repo, "check") == 0


def test_exclude_opts_out_of_base_ai_file(tmp_path):
    repo = make_repo(tmp_path, {
        "Cargo.toml": "",
        ".standards/zoo.yml": "stacks: [rust]\nexclude: [.github/instructions/zoo-base.instructions.md]\n",
    })
    sync(repo, "onboard")
    assert not (repo / ".github/instructions/zoo-base.instructions.md").exists()
    lock = json.loads((repo / ".standards/zoo.lock.json").read_text())
    assert ".github/instructions/zoo-base.instructions.md" not in lock["files"]


def test_sync_is_idempotent(tmp_path):
    repo = make_repo(tmp_path, {"App.csproj": "<Project/>"})
    sync(repo, "onboard")
    assert zoo_sync.run_sync(repo, STANDARDS, onboard=False) == []


def test_onboard_replaces_template_readme_but_not_real_one(tmp_path):
    repo = make_repo(tmp_path, {"Cargo.toml": "", "README.md": zoo_sync.REPLACE_MARKER + "\n# zoo-template\n"})
    sync(repo, "onboard")
    assert "zoo-template" not in (repo / "README.md").read_text()
    (repo / "README.md").write_text("# mine\n")
    (repo / ".standards/zoo.lock.json").unlink()
    sync(repo, "onboard")
    assert (repo / "README.md").read_text() == "# mine\n"
