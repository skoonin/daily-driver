"""Banned-token lint for shipped Claude commands and agent prompts.

Catches stale references that survive renames or deletions: command names
removed in W-prompt-sync, schema fields obsoleted by W9, scheduler renames
from W8, jobs rename from W2. The list grows when historical churn leaves
landmines that grep can detect mechanically.

`claude_code` is banned too: every harness gets the same steps, so no shipped
prompt branches on the harness.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from daily_driver.core.templating import render_for_plugins

_PROMPT_ROOTS = (
    Path(__file__).resolve().parents[2]
    / "source"
    / "daily_driver"
    / "resources"
    / "slash_commands"
    / "daily-driver",
    Path(__file__).resolve().parents[2]
    / "source"
    / "daily_driver"
    / "resources"
    / "agents"
    / "daily-driver",
)

BANNED_TOKENS = (
    "app-NNN",
    "app_id",
    "install-scheduler",
    "uninstall-scheduler",
    "materialize",
    "materialize.lock",
    "scrape-jobs",
    "daily-driver read",
    "ensure-daily-dir",
    "gather notes",
    "claude_code",
)


def _shipped_prompt_files() -> list[Path]:
    files: list[Path] = []
    for root in _PROMPT_ROOTS:
        if not root.is_dir():
            continue
        files.extend(sorted(root.glob("*.md")))
    return files


_FILES = _shipped_prompt_files()
_PARAMS = [(f, tok) for f in _FILES for tok in BANNED_TOKENS]


def test_shipped_prompt_files_discovered() -> None:
    """Guard against the test silently passing because globbing found nothing."""
    assert _FILES, f"no shipped prompt files found under {_PROMPT_ROOTS}"


_TEMPLATES_DIR = (
    Path(__file__).resolve().parents[2]
    / "source"
    / "daily_driver"
    / "resources"
    / "templates"
)
_RENDERED_FILES = [
    *_FILES,
    _TEMPLATES_DIR / "workspace-readme.md.j2",
    _TEMPLATES_DIR / "context.md",
]


@pytest.mark.parametrize("path", _RENDERED_FILES, ids=lambda p: p.name)
def test_inline_block_tag_never_ends_a_line(path: Path) -> None:
    """trim_blocks eats the newline after a block tag.

    That is right for a tag alone on its line, but a tag ending a line of
    text would join it to the next line. End such a line with `+%}` instead.
    """
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped.endswith("%}") or stripped.endswith("+%}"):
            continue
        assert (
            stripped.startswith("{%") and stripped.count("{%") == 1
        ), f"{path.name}:{number} ends with an inline block tag; use `+%}}`"


@pytest.mark.parametrize(("path", "token"), _PARAMS, ids=lambda v: str(v))
def test_shipped_prompt_has_no_banned_token(path: Path, token: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert token not in text, (
        f"banned token {token!r} found in {path.name}; "
        "rename/remove the reference to match current CLI surface"
    )


_SCHEDULE_ONLY = "HH:MM - HH:MM |"
_PRIORITIES_ONLY = "| # | Item | Why here |"


@pytest.mark.parametrize("plugins", [set(), {"job_search"}], ids=["core", "job_search"])
@pytest.mark.parametrize("path", _FILES, ids=lambda p: p.name)
def test_each_plan_style_gets_only_its_own_plan_format(
    path: Path, plugins: set[str]
) -> None:
    source = path.read_text(encoding="utf-8")

    schedule = render_for_plugins(source, plugins, plan_style="schedule")
    priorities = render_for_plugins(source, plugins, plan_style="priorities")

    assert _PRIORITIES_ONLY not in schedule
    assert _SCHEDULE_ONLY not in priorities
    if path.name in ("day-start.md", "work-planner.md"):
        assert _SCHEDULE_ONLY in schedule
        assert _PRIORITIES_ONLY in priorities


# Headline phrases of the default plan format, so a change to the schedule
# branch is a deliberate edit to this list.
_SCHEDULE_PHRASES = {
    "day-start.md": (
        "**Today's Schedule** — Meetings and fixed commitments with time blocks",
        "**Proposed Plan** — Time-blocked plan starting from `current_time`",
        "Use `current_time` as the earliest start for any planned work block.",
    ),
    "check-in.md": ("**Current Time vs Remaining Blocks**",),
    "work-planner.md": (
        "Deep work blocks should be 60-90 minutes minimum.",
        "Leave 20% buffer for unexpected work or interruptions.",
        "5. Propose a time-blocked plan for the day",
    ),
}


@pytest.mark.parametrize("name", sorted(_SCHEDULE_PHRASES))
def test_schedule_style_keeps_the_time_blocked_plan(name: str) -> None:
    path = next(path for path in _FILES if path.name == name)
    source = path.read_text(encoding="utf-8")

    schedule = render_for_plugins(source, set(), plan_style="schedule")
    priorities = render_for_plugins(source, set(), plan_style="priorities")

    for phrase in _SCHEDULE_PHRASES[name]:
        assert phrase in schedule
        assert phrase not in priorities


@pytest.mark.parametrize("plan_style", ["schedule", "priorities"])
def test_day_end_does_not_plan_tomorrow(plan_style: str) -> None:
    path = next(path for path in _FILES if path.name == "day-end.md")
    text = render_for_plugins(
        path.read_text(encoding="utf-8"), set(), plan_style=plan_style
    )

    assert "Plan Tomorrow" not in text
    assert "plan tomorrow now" not in text
    assert "TOMORROW_PLAN" not in text
    assert "Do not plan tomorrow in this session." in text
