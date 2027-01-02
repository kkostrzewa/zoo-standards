import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import rebrand  # noqa: E402

# These don't call rebrand.main(): it runs this test suite, which would recurse.


# Built from OLD_PREFIX so they still differ from it after a rebrand.
@pytest.mark.parametrize("template", ["{}2", "my2{}", "q{}q"])
def test_replaced_text_has_no_leftovers(template):
    prefix = template.format(rebrand.OLD_PREFIX)
    text = "zoo-standards zoo_sync Zoo.Feeder ZOO_APP_ID"
    assert rebrand.has_old_prefix(text, prefix)
    assert not rebrand.has_old_prefix(rebrand.make_replacer(prefix)(text), prefix)


def test_missed_name_is_found_next_to_a_prefix_containing_it():
    assert rebrand.has_old_prefix("zoo2-standards and zoo-template", "zoo2")


def test_reset_version(tmp_path):
    (tmp_path / "standards").mkdir()
    (tmp_path / ".claude-plugin").mkdir()
    version = tmp_path / "standards/VERSION"
    plugin = tmp_path / ".claude-plugin/marketplace.json"
    version.write_text("3.2.1\n")
    plugin.write_text('{"version": "3.2.1"}')
    rebrand.reset_version([tmp_path], dry=True)
    assert version.read_text() == "3.2.1\n"
    rebrand.reset_version([tmp_path], dry=False)
    assert version.read_text() == "1.0.0\n"
    assert plugin.read_text() == '{"version": "1.0.0"}'


def test_license_keeps_its_copyright_notice(tmp_path):
    notice = "Copyright (c) 2026 Kevin Kostrzewa\n"
    (tmp_path / "LICENSE").write_text(notice)
    (tmp_path / "plugin.json").write_text('"Kevin Kostrzewa"')
    rebrand.rebrand([tmp_path], "acme", "Acme Inc", "ostrich", dry=False)
    assert (tmp_path / "LICENSE").read_text() == notice
    assert (tmp_path / "plugin.json").read_text() == '"Acme Inc"'
