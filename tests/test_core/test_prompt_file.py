"""The shipped commands, in the form each harness reads them."""

from __future__ import annotations

from pathlib import Path

import yaml

from daily_driver.core.prompt_file import command_file, write_prompt_file
from daily_driver.core.workspace import Workspace


def _workspace(tmp_path: Path) -> Workspace:
    root = tmp_path / "ws"
    root.mkdir()
    return Workspace.init(root)


def test_prompt_file_holds_persona_then_instructions(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)

    path = write_prompt_file(workspace, command="/daily-driver:day-start")

    assert path == workspace.ephemeral_dir / "prompts" / "day-start.md"
    text = path.read_text(encoding="utf-8")
    assert text.index("daily-driver planning assistant") < text.index(
        "Morning planning session"
    )


def test_prompt_file_strips_frontmatter_and_template_tags(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)

    text = write_prompt_file(workspace, command="/daily-driver:check-in").read_text(
        encoding="utf-8"
    )

    assert not text.startswith("---")
    assert "name: check-in" not in text
    for token in ("~/.claude", "/daily-driver:", "{%"):
        assert token not in text
    assert "`daily-driver day-start`" in text


def test_prompt_file_is_the_command_file_body(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    source = (
        Path(__file__).resolve().parents[2]
        / "source/daily_driver/resources/slash_commands/daily-driver/day-end.md"
    ).read_text(encoding="utf-8")

    prompt = write_prompt_file(workspace, command="/daily-driver:day-end")
    command = command_file(workspace.config, name="day-end", text=source)

    assert command.endswith("\n---\n\n" + prompt.read_text(encoding="utf-8"))


def test_command_file_has_description_frontmatter_then_the_prompt(
    tmp_path: Path,
) -> None:
    workspace = _workspace(tmp_path)
    source = (
        '---\nname: check-in\ndescription: "Mid-day check-in: review progress"\n---\n\n'
        "Body\n"
    )

    text = command_file(workspace.config, name="check-in", text=source)

    frontmatter, body = text.removeprefix("---\n").split("\n---\n", 1)
    assert yaml.safe_load(frontmatter) == {
        "description": "Mid-day check-in: review progress"
    }
    assert body.startswith("\n# Role: work-planner\n\n")
    assert body.endswith("\n# Session: check-in\n\nBody\n")


def test_command_file_gives_the_persona_only_to_session_commands(
    tmp_path: Path,
) -> None:
    workspace = _workspace(tmp_path)

    text = command_file(
        workspace.config, name="summary", text="---\ndescription: d\n---\n\nBody\n"
    )

    assert text == "---\ndescription: d\n---\n\n# Session: summary\n\nBody\n"


def test_command_file_without_frontmatter_has_none(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)

    text = command_file(workspace.config, name="plugin-cmd", text="Body\n")

    assert text == "# Session: plugin-cmd\n\nBody\n"
