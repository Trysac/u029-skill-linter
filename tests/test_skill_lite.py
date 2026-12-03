"""The agent skill script in skill/skill-linter must report what the library reports."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

from skill_linter import lint_skill

SKILL = Path(__file__).parents[1] / "skill" / "skill-linter"
SCRIPT = SKILL / "scripts" / "skill_lint.py"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("skill_lint_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = _load_script()

GOOD = (
    "---\nname: demo\ndescription: Does a thing. Use when the user asks for a thing.\n---\n# Demo\n"
)

CASES = {
    "good": GOOD,
    "no_fence": "# no frontmatter\n",
    "unclosed": "---\nname: demo\n",
    "missing_desc": "---\nname: demo\n---\nbody\n",
    "bad_name": GOOD.replace("name: demo", "name: Demo_X"),
    "folder_mismatch": GOOD.replace("name: demo", "name: other"),
    "reserved": GOOD.replace("name: demo", "name: claude-helper"),
    "no_cue": GOOD.replace("Use when the user asks for a thing.", "Plain text."),
    "xml": GOOD.replace("Does a thing.", "Does <b>a</b> thing."),
    "long_desc": GOOD.replace("Does a thing.", "x" * 1100),
    "dup_key": GOOD.replace("name: demo", "name: demo\nname: demo"),
    "block_desc": "---\nname: demo\ndescription: >\n  Folded. Use when\n  needed.\n---\nbody\n",
    "metadata": "---\nname: demo\ndescription: Use when asked.\nmetadata:\n  a: b\n---\nbody\n",
    "links": GOOD + "[ok](SKILL.md) [gone](missing.md) [out](../x.md) `[c](nope.md)`\n"
    "```\n[f](nope.md)\n```\n[web](https://example.com) [anchor](#top)\n",
    "long_body": GOOD + "line\n" * 600,
    "bad_utf8": b"---\nname: \xff\n---\n",
}


@pytest.mark.parametrize("label", sorted(CASES))
def test_script_matches_library(label: str, tmp_path: Path) -> None:
    folder = tmp_path / ("other" if label == "folder_mismatch" else "demo")
    folder.mkdir()
    content = CASES[label]
    data = content if isinstance(content, bytes) else content.encode("utf-8")
    (folder / "SKILL.md").write_bytes(data)
    expected = [
        {
            "path": f.path,
            "line": f.line,
            "rule": f.rule,
            "severity": f.severity,
            "message": f.message,
        }
        for f in lint_skill(folder)
    ]
    assert script.lint_skill(folder) == expected


def test_shipped_skill_is_clean() -> None:
    assert script.lint_skill(SKILL) == []


def test_cli_exit_codes_and_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "SKILL.md").write_text(GOOD, encoding="utf-8")
    assert script.main([str(folder), "--strict"]) == 0
    (folder / "SKILL.md").write_text(GOOD.replace("Use when", "Used if"), encoding="utf-8")
    assert script.main([str(folder)]) == 0
    assert script.main([str(folder), "--strict", "--format", "json"]) == 1
    rows = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert rows[0]["rule"] == "S005"
    assert script.main([str(tmp_path / "missing")]) == 2
