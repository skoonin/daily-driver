"""The shipped commands, in the form each harness reads them.

Claude Code and opencode get the same instructions:

- a command file, which `generate` writes under `.claude/commands/` and
  `.opencode/commands/` so the commands work in a session opened by hand;
- the prompt file, through the `{prompt_file}` placeholder of a provider's
  `run` or `resume` template.

A session command carries the work-planner persona inline, so every harness
and every way of starting the session gets the same persona.
"""

from __future__ import annotations

import importlib.resources
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from daily_driver.core.templating import render_text
from daily_driver.core.workspace import Workspace

if TYPE_CHECKING:
    from daily_driver.core.config_models import Config

# Shipped prompts live in a `daily-driver` folder inside each package; the
# hyphen makes it a plain directory, reached with joinpath.
_COMMANDS_PACKAGE = "daily_driver.resources.slash_commands"
_AGENTS_PACKAGE = "daily_driver.resources.agents"
_SHIPPED_DIR = "daily-driver"

_PERSONA = "work-planner"
_SESSION_COMMANDS = frozenset({"day-start", "day-end", "check-in"})


def _split_frontmatter(text: str) -> tuple[str | None, str]:
    """The YAML frontmatter (or None) and the body after it."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return None, text
    return text[4:end], text[end + len("\n---\n") :].lstrip("\n")


def _shipped(package: str, name: str) -> str | None:
    source = importlib.resources.files(package).joinpath(_SHIPPED_DIR, f"{name}.md")
    return source.read_text(encoding="utf-8") if source.is_file() else None


def _command_body(config: Config, *, name: str, text: str) -> str:
    """The persona for a session command, then the instructions, rendered."""
    persona = _shipped(_AGENTS_PACKAGE, _PERSONA) if name in _SESSION_COMMANDS else None
    # Headings keep the instructions from reading as the persona's last section.
    sections = [(f"# Role: {_PERSONA}", persona), (f"# Session: {name}", text)]
    parts = [
        f"{heading}\n\n" + render_text(_split_frontmatter(body)[1], config)
        for heading, body in sections
        if body is not None
    ]
    return "\n\n".join(part.strip() for part in parts) + "\n"


def write_prompt_file(workspace: Workspace, *, command: str) -> Path:
    """Write the prompt for `command` (e.g. `/daily-driver:day-start`); return its path."""
    name = command.rpartition(":")[2].lstrip("/")
    instructions = _shipped(_COMMANDS_PACKAGE, name)
    if instructions is None:
        raise ValueError(f"no shipped instructions for {command!r}")
    path = workspace.ephemeral_dir / "prompts" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        _command_body(workspace.config, name=name, text=instructions),
        encoding="utf-8",
    )
    return path


def command_file(config: Config, *, name: str, text: str) -> str:
    """A shipped command as a Claude Code or opencode command file.

    Both read `description` from the frontmatter and run the body as the
    prompt. `name` would be an unknown field in opencode, so only
    `description` is kept.
    """
    frontmatter, _ = _split_frontmatter(text)
    meta = yaml.safe_load(frontmatter) if frontmatter else None
    description = meta.get("description") if isinstance(meta, dict) else None
    body = _command_body(config, name=name, text=text)
    if description is None:
        return body
    header = yaml.safe_dump(
        {"description": description}, allow_unicode=True, sort_keys=False, width=1000
    )
    return f"---\n{header}---\n\n{body}"
