"""paths subcommand: print workspace-resolved paths for shell pipelines."""

from __future__ import annotations

import argparse

from daily_driver.cli._common import add_global_flags, resolve_workspace
from daily_driver.cli.commands._utils import resolve_date
from daily_driver.core.console import Console
from daily_driver.core.daily_state import state_path as daily_state_path
from daily_driver.core.workspace import (
    WorkspaceError,
    daily_dir,
    daily_file,
    previous_notes_file,
)

_CHOICES = (
    "root",
    "state",
    "ephemeral",
    "tracker",
    "daily",
    "daily-plan",
    "daily-notes",
    "daily-state",
)


def add_parser(
    subparsers: argparse._SubParsersAction,  # type: ignore[type-arg]
    parents: list[argparse.ArgumentParser],
) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "paths",
        parents=parents,
        help="Print resolved workspace paths (root, state, daily plan/notes)",
    )
    parser.add_argument(
        "kind",
        choices=_CHOICES,
        help="Which path to print",
    )
    parser.add_argument(
        "-d",
        "--date",
        default=None,
        help="ISO date (YYYY-MM-DD) for daily/daily-plan/daily-notes (default: today)",
    )
    parser.add_argument(
        "-j",
        "--json",
        action="store_true",
        default=False,
        help="Emit all paths as JSON instead of a single path",
    )
    parser.add_argument(
        "--previous",
        action="store_true",
        default=False,
        help="With daily-notes: the latest notes file before --date, if any",
    )
    add_global_flags(parser)
    parser.set_defaults(func=run, paths_parser=parser)
    return parser


def run(args: argparse.Namespace) -> int:
    if args.previous and (args.kind != "daily-notes" or args.json):
        args.paths_parser.error(
            "--previous works only with daily-notes, without --json"
        )

    try:
        workspace = resolve_workspace(args)
    except WorkspaceError as exc:
        Console.error(str(exc))
        return 1

    try:
        when = resolve_date(args.date)
    except ValueError as exc:
        raise SystemExit(f"error: invalid --date: {args.date}") from exc

    if args.previous:
        previous = previous_notes_file(workspace.root, when)
        if previous is None:
            Console.info(f"no notes before {when.isoformat()}")
        else:
            print(previous)
        return 0

    if getattr(args, "json", False):
        from daily_driver.core.tracker import Tracker

        daily = daily_dir(workspace.root, when)
        payload = {
            "root": str(workspace.root),
            "state_dir": str(workspace.state_dir),
            "ephemeral_dir": str(workspace.ephemeral_dir),
            "tracker": str(Tracker(workspace).path),
            "daily": str(daily),
            "daily_plan": str(daily_file(workspace.root, when, "plan")),
            "daily_notes": str(daily_file(workspace.root, when, "notes")),
            "daily_state": str(daily_state_path(workspace, when)),
        }
        Console.emit_json(payload)
        return 0

    if args.kind == "root":
        print(workspace.root)
    elif args.kind == "state":
        print(workspace.state_dir)
    elif args.kind == "ephemeral":
        print(workspace.ephemeral_dir)
    elif args.kind == "tracker":
        from daily_driver.core.tracker import Tracker

        print(Tracker(workspace).path)
    elif args.kind == "daily":
        print(daily_dir(workspace.root, when))
    elif args.kind == "daily-plan":
        print(daily_file(workspace.root, when, "plan"))
    elif args.kind == "daily-notes":
        print(daily_file(workspace.root, when, "notes"))
    elif args.kind == "daily-state":
        print(daily_state_path(workspace, when))
    return 0
