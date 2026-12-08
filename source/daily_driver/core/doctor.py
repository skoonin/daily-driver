"""Doctor checks for installation health and workspace drift.

Pure check logic; no argparse. The CLI wrapper lives in cli/commands/doctor.py.
"""

from __future__ import annotations

import importlib.metadata
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from daily_driver.core import version_stamp
from daily_driver.core.workspace import Workspace

if TYPE_CHECKING:
    from daily_driver.core.config_models import Config
    from daily_driver.core.providers import Provider

Status = Literal["OK", "WARNING", "ERROR"]

_REQUIRED_DEPS = ["pydantic", "pyyaml", "rich", "jinja2"]


@dataclass
class CheckResult:
    name: str
    status: Status
    detail: str
    fix_hint: str | None = None
    # A plugin's self-contained repair, run by --fix without core importing
    # plugin code. Core's own fixes (regenerating drift/contract files) are
    # dispatched directly in fix(); they need no callable. Excluded from
    # equality so result-list assertions in tests stay value-based.
    plugin_fixer: Callable[[], None] | None = field(default=None, compare=False)


def _check_python_version() -> CheckResult:
    v = sys.version_info
    version_str = f"{v.major}.{v.minor}.{v.micro}"
    if v >= (3, 11):
        return CheckResult(
            name="Python version",
            status="OK",
            detail=f"Python {version_str}",
        )
    return CheckResult(
        name="Python version",
        status="ERROR",
        detail=f"Python {version_str} — requires 3.11+",
        fix_hint="Upgrade Python to 3.11 or later.",
    )


def _check_python_deps() -> list[CheckResult]:
    results = []
    for pkg in _REQUIRED_DEPS:
        try:
            version = importlib.metadata.version(pkg)
            results.append(
                CheckResult(
                    name=f"dep:{pkg}",
                    status="OK",
                    detail=f"{pkg} {version}",
                )
            )
        except importlib.metadata.PackageNotFoundError:
            results.append(
                CheckResult(
                    name=f"dep:{pkg}",
                    status="ERROR",
                    detail=f"{pkg} not installed",
                    fix_hint="Reinstall Daily Driver: pipx reinstall daily-driver",
                )
            )
    return results


def provider_check(provider: Provider, serves: list[str]) -> CheckResult:
    """Whether one provider can run: its program on PATH, or its server up.

    An HTTP server must also list the provider's model. Failures are WARNING,
    matching the drift convention: doctor reports, the run decides.
    """
    from daily_driver.integrations import provider as ai

    name = f"ai:{provider.name}"
    runs = ", ".join(serves)
    settings = provider.settings
    program = ai.program(settings)
    if program is not None:
        path = shutil.which(program)
        if path:
            return CheckResult(name, "OK", f"{program} at {path}; runs {runs}")
        return CheckResult(
            name,
            "WARNING",
            f"{program} not found on PATH; it runs {runs}",
            fix_hint=(
                f"Install {program}, or route these tasks to another provider "
                "under ai.providers."
            ),
        )
    try:
        served = ai.list_models(provider, timeout=5)
    except ai.AIInvocationError as exc:
        return CheckResult(
            name,
            "WARNING",
            f"{exc}; it runs {runs}",
            fix_hint=(
                f"Start the server at {settings.base_url}, or check that "
                f"ai.providers.{provider.name}.base_url points at an "
                "OpenAI-compatible server."
            ),
        )
    if settings.model not in served:
        return CheckResult(
            name,
            "WARNING",
            f"{settings.base_url} does not list model {settings.model!r}; it runs {runs}",
            fix_hint=(
                f"Load or download {settings.model}, or change "
                f"ai.providers.{provider.name}.model."
            ),
        )
    return CheckResult(
        name, "OK", f"{settings.base_url} serves {settings.model}; runs {runs}"
    )


def _check_workspace_drift(workspace: Workspace) -> CheckResult:
    from daily_driver.core import manifest

    missing = manifest.missing_files(workspace.root, workspace.state_dir)
    expected = version_stamp.expected(workspace.version, workspace.config)
    stamped = version_stamp.read(workspace.state_dir)

    if missing:
        n = len(missing)
        preview = ", ".join(missing[:3]) + (", ..." if n > 3 else "")
        return CheckResult(
            name="Workspace drift",
            status="WARNING",
            detail=f"{n} managed file(s) missing from disk: {preview}",
            fix_hint="Run: daily-driver doctor --fix",
        )
    if stamped != expected:
        if stamped is not None:
            stamped_version, was, was_style = version_stamp.split(stamped)
            _, now, now_style = version_stamp.split(expected)
            if stamped_version == workspace.version and was != now:
                return CheckResult(
                    name="Workspace drift",
                    status="WARNING",
                    detail=(
                        f"plugins changed ({', '.join(was) or 'none'} -> "
                        f"{', '.join(now) or 'none'}): managed files need "
                        "regeneration"
                    ),
                    fix_hint=(
                        "Run: daily-driver doctor --fix, then daily-driver "
                        "scheduler install if you use the scheduler"
                    ),
                )
            if stamped_version == workspace.version:
                return CheckResult(
                    name="Workspace drift",
                    status="WARNING",
                    detail=(
                        f"plan_style changed ({was_style} -> {now_style}): "
                        "managed files need regeneration"
                    ),
                    fix_hint="Run: daily-driver doctor --fix",
                )
        return CheckResult(
            name="Workspace drift",
            status="WARNING",
            detail=f"workspace at {workspace.root} needs regeneration",
            fix_hint="Run: daily-driver doctor --fix",
        )
    return CheckResult(
        name="Workspace drift",
        status="OK",
        detail=f"workspace at {workspace.root} is up to date",
    )


def _check_daily_state_writable(workspace: Workspace) -> CheckResult:
    """Daily-state YAML lives at <ephemeral_dir>/daily/; verify the dir is writable."""
    import tempfile

    daily_dir = workspace.ephemeral_dir / "daily"
    try:
        daily_dir.mkdir(parents=True, exist_ok=True)
        # NamedTemporaryFile cleans up via context manager even if write/close
        # raises mid-flight, so the probe never leaks a stray dotfile on the
        # error path.
        with tempfile.NamedTemporaryFile(
            mode="w",
            prefix=".doctor-write-probe-",
            dir=daily_dir,
            delete=True,
        ):
            pass
    except OSError as exc:
        return CheckResult(
            name="Daily-state writable",
            status="ERROR",
            detail=f"{daily_dir} is not writable: {exc}",
            fix_hint=f"Check filesystem permissions on {daily_dir}",
        )
    return CheckResult(
        name="Daily-state writable",
        status="OK",
        detail=f"{daily_dir} is writable",
    )


def _check_init_contract(workspace: Workspace) -> list[CheckResult]:
    """Verify every entry in the init contract is satisfied on disk."""
    from daily_driver.core.contract import check as contract_check

    violations = contract_check(workspace.root)
    if not violations:
        return [
            CheckResult(
                name="Init contract",
                status="OK",
                detail="all contract entries satisfied",
            )
        ]
    results = []
    for v in violations:
        results.append(
            CheckResult(
                name=f"contract:{v.rel_path}",
                status="ERROR",
                detail=v.detail,
                fix_hint="Run: daily-driver doctor --fix",
            )
        )
    return results


def _load_workspace_config(workspace: Workspace) -> Config | str | Exception:
    """Load `.dd-config.yaml` for a workspace.

    Returns the parsed Config on success, the literal string "missing" when
    no config file exists, or the exception object when parsing fails so
    callers can render a useful diagnostic row instead of silently
    omitting it.
    """
    from daily_driver.core.config import load as load_config

    cfg_path = workspace.root / ".dd-config.yaml"
    if not cfg_path.is_file():
        return "missing"
    try:
        return load_config(cfg_path)
    except Exception as exc:  # noqa: BLE001
        return exc


def _check_ignored_settings(workspace: Workspace) -> list[CheckResult]:
    """One row per setting the load ignores.

    The workspace has loaded this file already, so reading it again succeeds.
    """
    from daily_driver.core.config import read_settings

    _, ignored = read_settings(workspace.root / ".dd-config.yaml")
    return [
        CheckResult(
            f"setting: {setting.path}",
            "ERROR",
            f"ignored; {setting.fix}",
            "edit .dd-config.yaml",
        )
        for setting in ignored
    ]


def _check_ai_providers(workspace: Workspace) -> list[CheckResult]:
    """One row per provider that runs a task, then unused user entries.

    Plugin tasks are routed through the same providers, so their rows appear
    here too, named `<plugin>.<task>`.
    """
    from daily_driver.core.providers import (
        resolved_provider,
        tasks_by_provider,
        unused_user_providers,
    )

    cfg = _load_workspace_config(workspace)
    if isinstance(cfg, str):  # "missing" sentinel: no config file present
        return []
    if isinstance(cfg, Exception):
        # A broken config would otherwise drop the AI rows without a word.
        return [
            CheckResult(
                name="AI providers",
                status="WARNING",
                detail=f".dd-config.yaml failed to load: {cfg}",
                fix_hint="Fix the YAML / schema in .dd-config.yaml.",
            )
        ]
    results = [
        provider_check(resolved_provider(cfg, name), serves)
        for name, serves in tasks_by_provider(cfg).items()
    ]
    results.extend(
        CheckResult(
            name=f"ai:{name}",
            status="WARNING",
            detail=f"ai.providers.{name} runs no task",
            fix_hint="Give it `tasks`, route a plugin to it, or delete it.",
        )
        for name in unused_user_providers(cfg)
    )
    return results


def _plugin_checks(workspace: Workspace) -> list[CheckResult]:
    """Run the doctor checks of each plugin switched on in this workspace.

    Plugin check functions are resolved by dotted path and imported lazily so
    core never eagerly loads plugin implementation modules at import time.
    """
    import importlib

    from daily_driver.plugins import enabled_plugins

    results: list[CheckResult] = []
    for plugin in enabled_plugins(workspace.config):
        if plugin.doctor_checks is None:
            continue
        module_path, _, attr = plugin.doctor_checks.rpartition(".")
        run = getattr(importlib.import_module(module_path), attr)
        results.extend(run(workspace))
    return results


def run_checks(workspace: Workspace | None = None) -> list[CheckResult]:
    """Run all doctor checks. If workspace is None, skip workspace-specific checks."""
    results: list[CheckResult] = []
    results.append(_check_python_version())
    results.extend(_check_python_deps())
    if workspace is None:
        # Without a workspace every task would run on the default provider.
        from daily_driver.core.providers import default_provider

        results.append(provider_check(default_provider(), ["every task"]))
    else:
        results.append(_check_workspace_drift(workspace))
        results.append(_check_daily_state_writable(workspace))
        results.extend(_check_init_contract(workspace))
        results.extend(_check_ignored_settings(workspace))
        results.extend(_check_ai_providers(workspace))
        results.extend(_plugin_checks(workspace))
    return results


def _run_plugin_fixers(results: list[CheckResult]) -> list[str]:
    """Invoke each failing check's plugin-supplied fixer.

    Plugin checks attach a `plugin_fixer` (e.g. install the Playwright browser);
    this runs them for rows that are not already OK. Returns the names of
    checks whose fixer completed without raising, so callers can report what
    was repaired.
    """
    from daily_driver.core.logging import get_logger

    log = get_logger(__name__)
    repaired: list[str] = []
    for r in results:
        if r.plugin_fixer is None or r.status == "OK":
            continue
        try:
            r.plugin_fixer()
        except (
            Exception
        ) as exc:  # noqa: BLE001 - any fixer error must not abort the batch
            # str(exc) is terse (e.g. "playwright exited 1"); stderr carries the
            # subprocess detail when the error type defines it.
            detail = getattr(exc, "stderr", "") or str(exc)
            log.warning("fix for %s failed: %s", r.name, detail)
            continue
        repaired.append(r.name)
    return repaired


def fix(
    results: list[CheckResult], workspace: Workspace | None = None
) -> list[CheckResult]:
    """Attempt to repair failing checks. Return post-fix re-run results.

    User-edited package-managed files are preserved; only missing or drifted
    (unedited) files are overwritten. Use reset() to unconditionally overwrite.

    ignore_drift is set True so generate runs even when the version stamp is
    current — a contract violation (e.g. a missing subdirectory) needs the
    generation body to run regardless of whether the version changed.
    """
    from daily_driver.core.generate import generate

    if workspace is not None and any(
        r.status != "OK"
        and (r.name == "Workspace drift" or r.name.startswith("contract:"))
        for r in results
    ):
        generate(workspace, ignore_drift=True, force_overwrite=False)

    _run_plugin_fixers(results)

    return run_checks(workspace)


def reset(workspace: Workspace) -> None:
    """Force regenerate .claude/ from package data, overwriting user edits."""
    from daily_driver.core.generate import generate

    generate(workspace, ignore_drift=True, force_overwrite=True)
