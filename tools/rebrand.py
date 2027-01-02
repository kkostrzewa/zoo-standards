#!/usr/bin/env python3
"""rebrand: make the zoo repos your team's repos.

Rewrites the GitHub owner and the "zoo" prefix everywhere: file contents,
file and folder names, and the repo folders themselves. Then it re-syncs any
consumer repos so their lock files match the renamed markers, resets the
standards version to 1.0.0, runs the tests, and fails if any "zoo" is left.

Run it on fresh clones (it edits in place):

    git clone https://github.com/kkostrzewa/zoo-standards
    git clone https://github.com/kkostrzewa/zoo-template
    python3 zoo-standards/tools/rebrand.py --owner acme --prefix ostrich \\
        zoo-standards zoo-template

    -> ostrich-standards/ and ostrich-template/, pointing at acme/ostrich-standards

Use --dry-run first to see what would change. Lines that link to the dot-star
blog post are left alone (credit, not branding); delete them if you like.
LICENSE files are left alone too: MIT requires keeping the copyright notice.

Afterwards: create the GitHub repos, push, and publish release v1.0.0 of
<prefix>-standards. Consumers pin @v1, so nothing works until it exists.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

OLD_OWNER = "kkostrzewa"
OLD_OWNER_NAME = "Kevin Kostrzewa"
OLD_PREFIX = "zoo"
SKIP_DIRS = {".git", "bin", "obj", "target", "node_modules", "__pycache__", ".pytest_cache"}
FIRST_VERSION = "1.0.0"  # your first release; the release workflow requires standards/VERSION to match
PROTECTED = "dot-star.blogspot.com"  # lines crediting the blog post keep their wording

# "zoo" as its own token: zoo-standards, zoo_sync, Zoo.Feeder, ZOO_APP_ID, "the Zoo team".
# Not inside other words (no letter before it, no lowercase letter after it).
TOKEN = re.compile(r"(?<![A-Za-z])(zoo|Zoo|ZOO)(?![a-z])")


def prefix_forms(prefix: str) -> dict[str, str]:
    return {"zoo": prefix, "Zoo": prefix.capitalize(), "ZOO": prefix.upper()}


def make_replacer(prefix: str):
    forms = prefix_forms(prefix)
    return lambda text: TOKEN.sub(lambda m: forms[m.group(1)], text)


def walk(root: Path):
    """Yield every path under root, children before parents (safe for renames)."""
    for p in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if not SKIP_DIRS & set(p.relative_to(root).parts):
            yield p


def rewrite_text(text: str, owner: str, owner_name: str | None, replace) -> str:
    out = []
    for line in text.splitlines(keepends=True):
        if PROTECTED in line:
            out.append(line)
            continue
        line = line.replace(OLD_OWNER, owner)
        if owner_name:
            line = line.replace(OLD_OWNER_NAME, owner_name)
        out.append(replace(line))
    return "".join(out)


def rebrand(roots: list[Path], owner: str, owner_name: str | None, prefix: str, dry: bool) -> list[Path]:
    replace = make_replacer(prefix)
    new_roots = []
    for root in roots:
        for p in walk(root):
            if p.is_file() and p.name != "LICENSE":
                try:
                    text = p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue  # binary file
                new = rewrite_text(text, owner, owner_name, replace)
                if new != text:
                    print(f"edit    {p}")
                    if not dry:
                        p.write_text(new, encoding="utf-8", newline="")
            new_name = replace(p.name)
            if new_name != p.name:
                print(f"rename  {p} -> {new_name}")
                if not dry:
                    p.rename(p.with_name(new_name))
        new_root = root.with_name(replace(root.name))
        if new_root != root:
            print(f"rename  {root} -> {new_root.name}")
            if not dry:
                root.rename(new_root)
        new_roots.append(root if dry else new_root)
    return new_roots


def reset_version(roots: list[Path], dry: bool) -> None:
    """Start the new standards repo at FIRST_VERSION instead of inheriting ours."""
    for root in roots:
        version = root / "standards" / "VERSION"
        if not version.exists():
            continue
        print(f"version {version} -> {FIRST_VERSION}")
        if dry:
            continue
        version.write_text(FIRST_VERSION + "\n", encoding="utf-8", newline="")
        plugin = root / ".claude-plugin" / "marketplace.json"
        if plugin.exists():
            text = plugin.read_text(encoding="utf-8")
            text = re.sub(r'("version":\s*)"[^"]*"', rf'\g<1>"{FIRST_VERSION}"', text)
            plugin.write_text(text, encoding="utf-8", newline="")


def has_old_prefix(text: str, prefix: str) -> bool:
    """True if the old prefix appears outside the new one (which may contain it, e.g. zoo2)."""
    new = [m.span() for form in prefix_forms(prefix).values() for m in re.finditer(re.escape(form), text)]
    return any(not any(a <= m.start() and m.end() <= b for a, b in new) for m in TOKEN.finditer(text))


def leftovers(roots: list[Path], prefix: str) -> list[str]:
    found = []
    for root in roots:
        for p in walk(root):
            if has_old_prefix(p.name, prefix):
                found.append(f"{p} (name)")
            if p.is_file():
                try:
                    lines = p.read_text(encoding="utf-8").splitlines()
                except UnicodeDecodeError:
                    continue
                found += [f"{p}:{i}: {l.strip()[:80]}" for i, l in enumerate(lines, 1)
                          if has_old_prefix(l, prefix) and PROTECTED not in l]
    return found


def verify(roots: list[Path], prefix: str) -> bool:
    ok = True
    standards = next((r for r in roots if (r / "sync" / f"{prefix}_sync.py").exists()), None)
    if standards is None:
        print("note: no standards repo among the roots; skipped re-sync and tests")
    else:
        script = standards / "sync" / f"{prefix}_sync.py"
        for r in roots:
            if (r / ".standards" / f"{prefix}.yml").exists():
                print(f"re-sync {r}")
                ok &= subprocess.run([sys.executable, str(script), "--repo", str(r),
                                      "--standards", str(standards)]).returncode == 0
                ok &= subprocess.run([sys.executable, str(script), "--repo", str(r),
                                      "--mode", "check"]).returncode == 0
        tests = subprocess.run([sys.executable, "-m", "pytest", "-q", str(standards / "tests")])
        ok &= tests.returncode == 0
    left = leftovers(roots, prefix)
    for l in left:
        print(f"LEFT    {l}")
    return ok and not left


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+", type=Path, help="repo folders to rebrand in place")
    ap.add_argument("--owner", required=True, help="GitHub user or org that will host the repos")
    ap.add_argument("--prefix", required=True, help="team prefix replacing 'zoo' (e.g. ostrich)")
    ap.add_argument("--owner-name", help="display name replacing the author's name in plugin metadata")
    ap.add_argument("--dry-run", action="store_true", help="list changes without making them")
    args = ap.parse_args(argv)

    # The prefix ends up in Python module names, C# namespaces and env vars.
    if not re.fullmatch(r"[a-z][a-z0-9]*", args.prefix):
        ap.error("--prefix must be lowercase letters and digits, starting with a letter")
    if args.prefix == OLD_PREFIX:
        ap.error("--prefix is already 'zoo'")
    for r in args.roots:
        if not r.is_dir():
            ap.error(f"{r} is not a folder")

    roots = rebrand([r.resolve() for r in args.roots], args.owner, args.owner_name, args.prefix, args.dry_run)
    reset_version(roots, args.dry_run)
    if args.dry_run:
        return 0
    if verify(roots, args.prefix):
        print(f"\nDone. Next: create the repos under {args.owner}, push, and publish "
              f"release v{FIRST_VERSION} of {args.prefix}-standards.")
        return 0
    print("\nRebrand finished with problems; see above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
