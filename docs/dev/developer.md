# Developer overview

Daily Driver is a pure-Python CLI. No compiled extensions, no non-Python assets beyond Jinja templates and packaged markdown. The package lives under `source/daily_driver/`.

## Product split

The program owns the durable record (tracker entries, daily notes, job leads, focus locks, config — all plain YAML/CSV on disk). The AI owns the conversation. The AI is a provider (Claude Code by default; see "AI providers" below) and does not retain information between sessions; the program does. Every piece of user-visible state is a file you can `cat`, diff, and commit, regardless of whether a provider was reachable when it was written.

## Module map

```
daily_driver/
├── __init__.py              # __version__ (single source of truth)
├── __main__.py              # python -m daily_driver entry
├── tasks.py                 # Task(name, mode, max_parallel=1) and the core tasks (leaf module; plugins import it)
├── cli/
│   ├── cli.py               # static _COMMANDS table + dispatch loop
│   ├── _common.py           # global-flag registration + post-parse configure()
│   └── commands/            # one module per subcommand; argparse + presentation only
├── core/                    # workspace, config, tracker, locking, generate, scheduler...
│   ├── providers.py         # ProviderConfig, built-in providers, merge/parent_provider, provider_for
│   ├── prompt_file.py       # prompt file for providers without .claude/
│   ├── model_file.py        # sets the model key in a program's JSON config
│   ├── console.py           # two-stream Rich Console (stdout + stderr)
│   ├── logging.py           # stdlib logger with plain counting StreamHandler on stderr
│   ├── progress.py          # domain-neutral live progress display (enlighten)
│   ├── templating.py        # Jinja rendering of shipped prompts and templates (plugin sections)
│   └── (no subprocess calls, no TTY/clock/network deps — pure unit-testable)
├── gathers/                 # read-only readers: calendar, git, sessions
├── integrations/            # subprocess + external-service boundary: provider,
│                            #   clipboard, launchd, git, icalbuddy, opencode, notify,
│                            #   calendar_write, terminal_launcher, playwright
├── plugins/                 # feature slices wired through a static registry
│   ├── __init__.py          # PLUGINS tuple, enabled_plugins(), _validate_registry (import-time check)
│   ├── _base.py             # Plugin / PackageDataDir frozen dataclasses (the contract)
│   ├── config.py            # PluginsConfig assembled from PLUGINS (extra="forbid")
│   └── job_search/          # the one shipped plugin
│       ├── cli.py           # jobs subcommand (add_parser / run)
│       ├── config.py        # JobSearchPlugin pydantic model (plugins.job_search)
│       ├── scheduler.py     # build_scheduled_jobs(ctx)
│       ├── doctor.py        # run_checks(workspace)
│       ├── jobs_archive.py  # prune stale jobs.csv rows
│       ├── jobs_lock.py     # flock guard for jobs.csv
│       ├── promote.py       # jobs promote: jobs.csv row -> tracker entry
│       ├── scraper_status.py  # last-run metadata
│       ├── templates/       # PACKAGE DATA — jobs.plist.j2 (Jinja)
│       └── scraper/         # job pipeline modules (full list under "Layer rules")
│           ├── enrichment/   # detail-page + LLM enrichers (EnrichedJob in/out)
│           └── sources/     # one module per source + shared helpers (_http.py, _boards.py)
└── resources/               # PACKAGE DATA — bundled into the wheel
    ├── slash_commands/daily-driver/  # shipped slash commands
    ├── agents/daily-driver/          # shipped agents
    ├── launchd/             # core plist Jinja templates (checkin.plist.j2)
    └── templates/           # scaffold + settings Jinja templates
```

### Layer rules

- **`cli/`** — argparse + Rich only. `add_parser(subparsers, parents)` + `run(args) -> int`. Non-trivial logic belongs in `core/<same-name>.py`. Use `core.console.Console` for user-facing status / errors; use `Console.emit_json(data)` for `--json` payloads and reserve bare `print()` for single resolved paths and plain stdout text.
- **`core/`** — business logic. No subprocess, no TTY, no network. Unit-testable in isolation.
- **`gathers/`** — typed readers returning pydantic models. No YAML, no printing.
- **`plugins/`** — feature slices wired through the static `PLUGINS` registry (no runtime discovery). Each plugin owns its CLI, config, and optional scheduler / doctor / package-data under `plugins/<name>/`. `job_search` is the reference plugin; its scraper lives at `plugins/job_search/scraper/` — focused modules `comp.py`, `parsing.py`, `csv_io.py`, `enrichment/` (detail-page + LLM enrichers), `models.py`, `context.py` (`ScrapeContext` + pipeline exceptions), `rows.py` (location filter, dedup keys, the dict -> model lift), `sink.py` (`_JobSink`, the run's durable-record writer), `scrape_all.py` (source fan-out orchestration), `runner.py` (the `run`/`run_backfill` entry points, enrichment waves, and run summary), `discovery.py` (`jobs discover-boards`: sweeps the ATS slug universe and caches role-matching boards), `closure.py` (board-diff closure: a stored row absent from a full-enumeration board's successfully-fetched listing gets marked closed), `verify.py` (`jobs verify`: per-URL liveness checks for windowed sources that never re-show an old posting), `countries.py` (JobSpy-derived country tables and the Apple location resolver), `descriptions.py` (sidecar store for job-description text), `normalize_location.py` (country-first location normalization), `roles.py` (role matching and search terms), and `scraper/sources/<name>.py` (one file per source; `_http.py` and `_boards.py` hold shared helpers). `sources/__init__.py` registers each source in the `SCRAPERS` dict. Past the source-adapter boundary every job is one frozen `EnrichedJob`: adapters emit wire-format dicts, `rows._enriched_from_scraped` lifts each to an `EnrichedJob` once, and enrichers / CSV read-write / backfill all operate on that single representation through one `CANONICAL_HEADER` (derived from `EnrichedJob.CSV_COLUMN_TO_ATTR`). See "Plugins" below and [extending.md](extending.md).
- **`integrations/`** — the single subprocess + external-service boundary. Every AI program or server call (`integrations/provider.py`), `pbcopy`, `launchctl`, `git`, `icalBuddy`, `opencode` (`integrations/opencode.py`, `list_sessions(query)`), and desktop-notification call goes through here. Wrappers raise domain exceptions (e.g. `provider` raises `AIInvocationError` / `AITimeoutError`; `git` raises `GitCommandError`) so callers handle typed failures instead of inspecting return codes. Tests monkeypatch one module instead of many.
- **`resources/`** — package data only, bundled into the wheel and accessed via `importlib.resources`: `slash_commands/daily-driver/` and `agents/daily-driver/` (shipped `.md`, rendered into the workspace `.claude/` tree), `launchd/` (core plist templates), and `templates/` (scaffold + settings Jinja, plus `providers.default.yaml`, the built-in AI providers). No importable logic.

## Runtime flow

`daily-driver` (console entry) → `daily_driver.cli.cli.app()`:

1. Argparse tree built from static `_COMMANDS` table (`_CORE_COMMANDS` plus the plugin commands). Only the invoked command's module is imported (`importlib.import_module`); every other command is a help-only stub built from `_TOP_HELP` — startup stays cheap.
2. Global flags (`--workspace`, `--verbose`/`-v`/`-vv`, `--quiet`, `--no-color`) are registered via `cli/_common.py:add_global_flags(parser)` on both the top-level parser and each leaf, AFTER local args, so they render under a "global options" group at the bottom of `--help`. All globals use `default=argparse.SUPPRESS`; reads must use `getattr(args, name, default)`.
3. `cli/_common.py:configure(args)` runs once after parse: it calls `core.logging.configure(verbosity)` (mapping `-q`/`-v`/`-vv` to `ERROR`/`INFO`/`DEBUG`; bare invocation is `WARNING`), then `Console.setup_for_user(quiet, verbose, no_color)`. Both helpers are idempotent — second calls remove the existing counting handler before re-attaching.
4. Most subcommands call `resolve_workspace(args)` (`cli/_common.py`), which reads `--workspace` with `getattr` and calls `Workspace.discover_or_fail(override=...)`. Precedence: `--workspace` flag, upward search for `.dd-config.yaml`, fail with `WorkspaceError`.
5. `core.config.load()` parses YAML (`safe_load`) and validates against `core.config_models.Config`. Pydantic v2, `extra="forbid"` at every nesting level. The load removes each `extra_forbidden` key and each key in `_REMOVED_SETTINGS` (`core/config.py`, plus each plugin's `removed_settings`), warns once per key on stderr, and validates the rest; `doctor` fails on those keys through `read_settings`. A wrong value fails at parse, not mid-command. A `daily_driver.output_dir` that is not `.` fails with `ConfigError`, because ignoring it would hide the user's data.
6. `core.version_stamp` compares the workspace's stamp against `version_stamp.expected(__version__, config)`: the package version, the names of the plugins switched on, and a `plan_style` other than the default (`1.3.0+job_search+plan_style=priorities`). On mismatch (an upgrade, a plugin switched on or off, or a `plan_style` change): `doctor --fix` and `init` regenerate; other subcommands proceed without touching the filesystem.
7. Subcommand `run(args)` does the work and returns an int exit code. Errors are caught at the top of `app()`, which also saves the traceback to `<state_dir>/logs/cli-error.log` when a workspace resolves. At `-v` or higher the daily_driver logger emits a full `logger.exception()` traceback to stderr. Otherwise `Console.error` prints `ExceptionName: message` (plus a `caused by:` line when there is one), or only the message for a `ConfigError`, which already says what to change. Non-zero exit either way — no tracebacks on happy-path failures.

Scheduled invocations go through the same entry point. `scheduler install` renders a `<job>.plist.j2` Jinja template with workspace-specific paths and calls `launchctl load`. Core jobs render from `resources/launchd/` (e.g. `checkin.plist.j2`); a plugin ships its own template alongside its code (`job_search` renders `plugins/job_search/templates/jobs.plist.j2`). stdout/stderr redirect to `.daily-driver/state/logs/launchd-<job>.{out,err}` via the plist.

## AI providers

A provider is data, not code. No AI-call code branches on a provider name. The built-in providers live in `resources/templates/providers.default.yaml` (`claude`, `opencode`, `lmstudio`, `ollama`). A user entry with a built-in's name merges over it field by field. Any other entry can start from one with `parent_provider`, one level deep. `tasks` is never inherited.

| Piece | Where | Job |
| --- | --- | --- |
| `Task(name, mode, max_parallel=1)`, `INTERACTIVE`, `SUMMARY`, `VOICE_UPDATE`, `CORE_TASKS` | `tasks.py` | Names the jobs. The mode is `interactive`, `agent`, or `text`. |
| `ProviderConfig`, `resolve_providers`, `validate_routes`, `provider_for(config, task, plugin=None)` | `core/providers.py` | Loads the built-ins, merges user entries, checks routes, and returns the `Provider` that runs a task. `parallel_calls(provider, task)` returns how many calls of a task may run at the same time: the task's `max_parallel`, lowered to the provider's `max_parallel` when that is set. `DEFAULT_PROVIDER` (`claude`) runs any task nobody claims. |
| `render`, `mint_session_id`, `spawn`, `invoke`, `list_models`, `available`, `AIInvocationError`, `AITimeoutError` | `integrations/provider.py` | Fills templates, runs a command or posts to an HTTP server, and normalizes every failure into one exception type. |
| `write_prompt_file` | `core/prompt_file.py` | Writes `.daily-driver/state/prompts/<command>.md` for providers whose `run` or `resume` template uses `{prompt_file}`. |
| `set_model`, `ModelFileError` | `core/model_file.py` | Sets one key in a JSON config before an interactive launch, for a provider with `model_file`, such as `opencode.json` for opencode. It edits the text in place, so every other byte stays. |
| `run_ai_task` | `cli/commands/_ai_task.py` | Wraps `invoke` with the status line and the error messages for `summary` and `voice-update`. |
| `_session.py` | `cli/commands/` | Shared launcher code: provider check, session pointer, `launch_fresh_and_record`, `reattach_or_fresh`. |

Rules:

- **Modes.** `interactive` uses the `run` and `resume` templates. `agent` (summary) uses `agent`, runs in the workspace, and reads the files that the program lists in the prompt. `text` (voice update, job review) uses `text` in a temporary directory that holds only the provider's `text_files`, or an HTTP provider. The prompt goes in on stdin and stdout is the answer. A command with a working directory also gets it as `PWD`.
- **Templates.** Each element is a string or a group (nested list). A group is dropped when any placeholder in it has no value. The program substitutes into each argument and starts the command without a shell.
- **Time limits.** `invoke` uses the explicit `timeout` argument, then the provider's `timeout`, then `MODE_TIMEOUTS` (text 180 s, agent 900 s).
- **Sessions.** A provider with `session_id` gets a minted ID per interactive launch. The session pointer stores the ID and the provider name. `invoke` mints an ID per headless call and runs `cleanup` in a `finally` block.
- **Same steps for every harness.** `core.prompt_file.command_file` writes each command for Claude Code and for opencode, and the prompt file holds the same body. day-start, day-end, and check-in carry the `work-planner` persona inline, so no harness has to load an agent. Shipped prompts do not branch on the harness; `tests/test_core/test_shipped_prompts.py` bans `claude_code` in them.
- **Doctor.** `core/doctor.py` shows one `ai:<provider>` row for each provider in use, from `tasks_by_provider`. It warns on `unused_user_providers`. `provider_check` tests the program on `PATH`, or the HTTP server and its model list.
- **Config.** `Config` runs `validate_routes` after load. Removed settings are listed in `_REMOVED_SETTINGS` with their replacement.

To add a harness or a model server, add a config entry. No code changes.

## Generate lifecycle

`generate(workspace, *, ignore_drift=False, force_overwrite=False)` writes the full package-managed set into the workspace:

- `.claude/commands/daily-driver/*.md` and `.opencode/commands/daily-driver/*.md`, the same file for each command from `resources/slash_commands/` (`core.prompt_file.command_file`): `description` frontmatter, then the body; day-start, day-end, and check-in carry the `work-planner` persona inline (manifest-guarded)
- `.claude/agents/daily-driver/*.md` from `resources/agents/` (manifest-guarded)
- `.claude/settings.local.json`, rendered from the template and merged (not manifest-guarded — see below)
- the rendered contract root templates (`ENTRIES`, e.g. `README.md`) (manifest-guarded)

Those are the only workspace paths generate touches; all other user files are sacred. Each `PackageDataDir` declares its source package and `.claude/` destination; `generate` walks core's baseline dirs plus the `package_data_dirs` of each plugin switched on.

Every `.md` file and root template is a Jinja template rendered by `core.templating.render_text` with `plugins` set to the names of the plugins on, so `{% if "job_search" in plugins %}` sections appear only in job-search workspaces. The renderer uses `trim_blocks`: a block tag alone on its line disappears cleanly, but a line of text ending in an inline tag must end `{% endif +%}` or it joins the next line (a lint test in `tests/test_core/test_shipped_prompts.py` enforces this). `init` renders `context.md` and `voice-profile.md` the same way, once.

Key invariants:

- **Version stamp written last.** A crash mid-generate leaves the stamp stale; the next invocation re-runs. Idempotent by construction.
- **The manifest forgets removed files.** At the end of a run `manifest.prune_missing` drops entries for files that are gone (stale removal, a `--reset` wipe). Every file still shipped was just rewritten, so a missing file is one the package no longer ships; without the prune, `doctor` would report it missing forever.
- **SHA-256 manifest guards user edits.** `_render_package_md` (the `.md` files) and `_render_contract_entries` (root templates) both check the manifest before overwriting and record each written file's hash. A user edit flips the hash; subsequent generates skip that file and log a warning. `doctor --fix` respects this; `doctor --reset` (`force_overwrite=True`) is the nuclear option that overwrites. `settings.local.json` is the exception — it merges rather than being manifest-guarded. A root template with no manifest record is also skipped when the file on disk differs from the render, because a `README.md` may predate the workspace; a matching file is recorded.
- **`settings.local.json` merges instead of overwriting.** Package-managed top-level keys are refreshed from the template; user-added top-level keys are preserved.
- **Concurrency.** Generate acquires an exclusive `generate.lock` under `ephemeral_dir` and re-checks drift inside the lock (double-checked locking).

## Init contract

`core/contract.py` codifies every artifact `daily-driver init` promises to produce. `doctor` runs `contract.check()` and surfaces violations as ERROR. A regression test counts files on disk after `generate(ignore_drift=True, force_overwrite=True)` so a broken wheel cannot pass: an `is_dir()` check passes even when the wheel contains zero `.md` files, which leaves the workspace with an empty `commands/daily-driver/` directory.

`check(workspace_root)` returns a list of `ContractViolation`, empty iff the contract holds. The checks are written inline (one caller — `doctor.py` — so a per-kind dispatch table was more indirection than it was worth):

| Path | Check |
| --- | --- |
| `.dd-config.yaml` | parses as the pydantic `Config` model |
| `.daily-driver/` | directory exists |
| `.daily-driver/version` | file exists |
| `.daily-driver/manifest.json` | exists + valid JSON |
| `.claude/settings.local.json` | exists + valid JSON |
| `context.md`, `voice-profile.md`, `.gitignore` | file exists |
| `README.md` (and any other `ENTRIES`) | file exists |
| `.claude/commands/daily-driver/` | `>= MIN_COMMANDS` (5) `*.md`; core ships exactly 5, so deleting any one is an ERROR |
| `.claude/agents/daily-driver/` | `>= MIN_AGENTS` (1) `*.md` |
| `.opencode/commands/daily-driver/` | `>= MIN_COMMANDS` (5) `*.md` |

`.claude/commands/user/` and `.claude/agents/user/` are user territory: `init` seeds the dirs but `generate` never writes there, so they are intentionally **excluded** from the contract — `doctor --fix` cannot regenerate user territory and reporting it as ERROR would produce a stuck state.

`ENTRIES` is the authoritative list of package-managed templates rendered into the workspace root (each a `ContractEntry(src, dst)`); `generate()` iterates it, so adding a managed root file means appending one entry and nothing else. To add a contract check beyond those, edit `check()` directly, then run `make test-unit`.

## Output registers

Daily Driver writes to four distinct output registers. Picking the wrong one is the most common output bug (status text on stdout breaks `| jq`; a data payload on stderr is invisible to a pipe). Use this table to choose:

| Register | API | Stream | Purpose | Gated by |
| --- | --- | --- | --- | --- |
| Rich Console (user-facing) | `Console.get_user_console().print` (payload) / `Console.info` / `Console.success` / `Console.warning` / `Console.error` | stdout for the user console; stderr for info/success/warning/error | Human-readable status, summaries, tables, and prompts | `--quiet` mutes `info`/`success` and the live progress block; payload prints, `warning`, and `error` always show |
| Logging (diagnostics) | `dd_logging.get_logger(__name__).{debug,info,warning,error}` | stderr | Module-level diagnostic trail for debugging a run after the fact | Log level (`-q`/`-v`/`-vv` map to ERROR/INFO/DEBUG; bare = WARNING) |
| Live progress block | `core.progress.RunProgress` (Groups / Items / Phases) | stderr (same object the log handler binds) | Pinned, in-place progress for a long run that owns the terminal | TTY-only; suppressed under `--quiet` and forced to plain lines on non-TTY / unresponsive TTY / `jobs run --json` |
| Machine output (stdout contract) | `Console.emit_json(data)` (wraps the payload as `{"schema": 1, "data": ...}`) or a bare `print()` of a single resolved path | stdout | A parseable contract for scripting (`--json`, `paths`) | Never gated -- a stable process contract |

The split keeps stdout a clean data channel: `daily-driver tracker list --json | jq` and `daily-driver jobs run --json` work because only the machine payload reaches stdout, while every status line, log line, and progress bar goes to stderr regardless of verbosity. The live progress block and the logging register deliberately share one underlying `sys.stderr` object so log lines scroll above the pinned bars on one channel.

## Console and logging

Two separate concerns, one shared Rich color theme.

**`core.console.Console`** — class-level (process-wide) two-stream Rich console:

- `_user_console` writes to **stdout**. Used for data payloads and user-facing text via `Console.get_user_console().print(...)`. `--quiet` does not mute it.
- `_log_console` writes to **stderr**. Used for status/diagnostic output: `Console.info` and `Console.success` (muted by `--quiet`), and `Console.warning` / `Console.error` (always visible — not gated by quiet).
- `setup_for_user(quiet, verbose, no_color)` is called once from `cli/_common.configure()`. The flags drive the gates above; `--no-color` sets `color_system=None` (markup and highlight stay on so structured output still renders).
- `soft_wrap=True` on the user console when stdout is piped, so JSON / TSV consumers don't get Rich-wrapped lines.

**`core.logging`** — stdlib `logging` configured for the `daily_driver` namespace only; third-party loggers are untouched.

- `configure(verbosity)` accepts `"quiet" | "normal" | "verbose" | "debug"` and maps to `ERROR / WARNING / INFO / DEBUG`. Attaches a single plain counting `StreamHandler` (`_WarnCountingHandler`) bound to `Console.get_log_console().file` — the same `sys.stderr` object the live display's enlighten manager binds — so log lines and pinned bars interleave on one stream. A stdlib `Formatter` gives `LEVEL message` at normal verbosity and `timestamp LEVEL message` from `-v` up; bare-mode warnings read as a clean `WARNING <message>`.
- Re-entrant: removes any existing `_WarnCountingHandler` on the logger before attaching a new one, so repeated `configure()` calls (tests, in-process re-runs) don't stack levels or handlers. `propagate=False` keeps lines from leaking to the root logger.
- `live_log_window(active)` is a context manager spanning a run that owns the terminal with a live progress display. Records stream live: enlighten's scroll region carries each plain stderr write above the pinned bars, so warnings surface as they happen instead of being held to the end. The window tallies WARN+ records (counting `JobSpy:*` lines too, once they're adopted) and closes with a terse `Warnings: N (shown above)` reconciliation line in normal mode (no timestamps), written to the handler's stream after the bars tear down. A no-op when inactive or before `configure()`. The bars render on any TTY except under quiet (`-q`), which suppresses the display and the progress lines; `-v`/`-vv` only raise how much (INFO/DEBUG) scrolls above them.
- `get_logger(name)` returns child loggers under `daily_driver.<name>` — use this in `core/`, `gathers/`, `plugins/`, never bare `logging.getLogger(__name__)` outside the package root.
- `log_query_window(logger, label, since, until)` is a convenience for emitting a DEBUG (`-vv`) line describing the resolved gather window; useful for diagnosing empty-result false negatives where the bug is window math rather than extraction.

**Routing rules:**

| Output kind | API | Stream | Gated by |
| --- | --- | --- | --- |
| Data payload (table, path) | `Console.get_user_console().print(...)` | stdout | never |
| Machine-readable JSON contract | `Console.emit_json(data)` | stdout | never (process contract) |
| Status / "ran N rows" | `Console.info(...)` | stderr | `--quiet` |
| Success summary | `Console.success(...)` | stderr | `--quiet` |
| Warning | `Console.warning(...)` | stderr | never |
| Error before exit | `Console.error(...)` | stderr | never |
| Wait on one long AI call | `Console.waiting(label)` | stderr | Spinner and elapsed time on a TTY; otherwise a start line and an end line (`info`, muted by `--quiet`) |
| Debug trace | `logger.debug(...)` | stderr | log level (`-vv`) |
| Long-running module log | `dd_logging.get_logger(__name__).info(...)` etc. | stderr | log level |

**`core.progress`** — a domain-neutral, app-wide live-progress foundation built on enlighten; `daily-driver jobs run` is the first consumer.

- `RunProgress` is a context manager owning an `enlighten.Manager` bound to the stderr console's `sys.stderr` (the same object the log handler binds, so bars and logs interleave on one channel). It exposes Groups (a header bar counting finished children, with a red `add_subcounter` for failures), Items (one bar per source), and Phases (counter sub-rows whose `advance` is a `ProgressCallback` for worker loops).
- Every row is one `manager.counter` created once and mutated in place (`count`, `total`, `desc`, `color`); bars persist (`leave=True`) and pin at 100% on finish with the result folded into the label (`linkedin  61 found`, red on failure). No auto-refresh thread, no ticking timer — liveness is real-event-driven. `Item.start(note=...)` sets a one-time expectation note for known-slow sources.
- A single `threading.Lock` guards facade state and the non-thread-safe enlighten calls. The one blocking operation — enlighten's cursor-position query during scroll-area setup — is issued once in `__enter__`, where an unresponsive terminal is detected and downgraded to plain mode. Facade methods are hard no-ops after `__exit__` (a `_closed` flag), so a worker finishing after a Ctrl-C teardown is safe.
- `Item.progress(completed, total)` advances a bar from a uniform signal: the orchestrator binds a per-source `report(done, total)` onto `ScrapeContext` (`_run_one`), and every scraper calls `ctx.report` against its own natural unit (term×country for JobSpy/Apple, boards for Greenhouse, categories for WeWorkRemotely, a single fetch for the rest) — one code path, no library-log parsing.
- Non-TTY mode (cron, launchd, CI, pipes) and unresponsive TTYs print discrete plain lines on finish instead of pinning bars.

## Flock model

All YAML reads/writes and the focus lock use `core.locking.file_lock` (wrapping `fcntl.flock`). Read-modify-write patterns acquire the lock **before** opening the data file. Lock files are separate from data files — a crash never corrupts the data. `tracker.lock`, `generate.lock`, and the jobs sentinel `jobs.lock` live under `ephemeral_dir` (`.daily-driver/state/`), not alongside the files they guard.

**Exception — `focus.lock` is lock-as-data by design.** It is intentionally both the flock and its own JSON payload (focus start/end/reason), so it does sit in `ephemeral_dir` next to nothing it guards but itself. Payload writes are atomic (temp file + `os.replace`) so a crash mid-write never leaves a truncated body; `focus status` reads it locklessly by design, keeping the launchd check-in hook's read path cheap.

## `jobs run` resilience

`jobs run` treats `jobs.csv` itself as the run's checkpoint — there is no separate state file. `sink._JobSink` owns the run's growing row list and dedup state and is the only writer:

- **Per-source append (atomic, commit-after-write).** As each source finishes (the `on_source_result` callback off `run_all_scrapers`), `_JobSink.append_source` classifies that source's rows, then — under one held `_rows_lock` + `jobs.lock` critical section — appends them to `jobs.csv` AND extends `rows`. Only after the file write succeeds does it commit the dedup-set growth, the funnel, and the run totals, so the in-memory state never claims rows the disk lacks (no phantom dedup entries). A write failure raises `ScraperError`; the `on_source_result` wrapper in `run()` catches it, marks just that source failed, and lets the remaining sources finish (per-source isolation).
- **Enrichment as in-place flush.** Enrichers replace row slots in `_JobSink.rows`; `_JobSink.flush()` re-reads `jobs.csv` and merges into it only the cells the program changed, then rewrites it through `csv_io.atomic_write_rows` under one held `_rows_lock` + `jobs.lock`. Each tracked row keeps two baselines: the model's cells (did the program change it?) and the file text last read or written (did the user?). A cell the user changed wins, deleted rows stay deleted (column order is not preserved), and the baselines advance only after a successful write. Board-diff closures are rechecked against the current row. The flush is atomic relative to a concurrent append; the lock is held only for the rewrite, never across LLM calls. `flush_periodic()` is the in-loop hook (after each phase, every ~25 LLM results): an `OSError` there is a **PERSISTENCE failure** — sets the sticky `persistence_degraded` flag, logs once, but enrichment continues. At run end `run()` warns if degraded and the final `flush()` propagates its failure loudly (after the completion manifest is written), so a silent disk problem can't masquerade as healthy.
- **Backfill reuses the driver.** `jobs backfill` shares the same `_JobSink` + `_enrich_wave` driver to resume empty rows. It reads and rewrites jobs.csv ALL inside one `jobs.lock` window held for the whole read -> enrich -> rewrite (so no other `jobs` command writes the file meanwhile) and builds the sink with `external_lock_held=True` so the per-flush sections don't re-take the non-reentrant flock. It also sets `skip_flush_if_unchanged` (no rewrite, and a lazy `pre_write_hook` backup, only when content changed) and mirrors `run()`'s degraded-save warning, naming the backup on a final-flush `OSError`.
- **Scrape/enrich overlap (shared budget by attempted identity).** When an Apple (phase 2) scrape follows phase 1, the phase-1 rows enrich in a background **wave** while Apple still scrapes; Apple's rows get a second wave afterward. The wave-1 thread and the appending coordinator thread serialize on `_JobSink._rows_lock`; slot replacement is GIL-atomic and never overlaps an appended index. Budgets are shared running totals: wave 1 reports the `fit_urls` it ATTEMPTED (the concurrent fit/notes driver's `attempted` out-param), wave 2 excludes those (`exclude_fit_urls`) so an attempted row — success OR failure — is never retried or double-charged, and sizes its budget as `cap − len(attempted)`. Backfill is the retry path for wave-1 failures.
- **Interrupts.** `SIGTERM` (a scheduled run's stop signal) is routed through the same graceful drain/flush path as Ctrl-C: the CLI installs a run-scoped handler (`enrichment/_shared.install_sigterm_handler`, main-thread-only, like the SIGINT notifier) that raises `KeyboardInterrupt`. The CLI exits `130` for `SIGINT`, `143` for `SIGTERM`. The interrupt-path flush is guarded — an `OSError` there is logged, not allowed to replace the `KeyboardInterrupt` (which would degrade the exit code and skip the manifest).
- **Manifest on every exit.** `run()` is a thin wrapper around `_run_impl` holding a `_RunState`; ANY exit that escapes — a Ctrl-C/SIGTERM during scraping or the overlap window, the csv-init `OSError`, or any crash — writes `jobs-last-run.json` with `interrupted=True` at the phase reached before re-raising. Clean completion writes `interrupted=False`. The manifest carries `phase_reached` (`scraping` / `detail` / `enrichment` / `complete`) and `interrupted`; `jobs status` prints a recovery line when the last run was cut short. (dry-run writes no manifest — it has no sink and returns before the write.)

## Extensibility

### Without forking

- **Tracker categories** — free-form: any name works with `-c`. List one under `tracker.categories` in `.dd-config.yaml` to require fields on it. See [configuration.md](../configuration.md#customization).
- **`plugins.job_search.*`** — sources, filters, locations, enrichment tuning all live in config.
- **Your own slash commands / agents** — any `.md` file under `.claude/commands/` or `.claude/agents/` outside the `daily-driver/` subdir is yours and never touched. See [configuration.md#customization](../configuration.md#customization).

### Requires a fork

- New core subcommand — add it to `_CORE_COMMANDS` and `_TOP_HELP` in `cli/cli.py`; no runtime discovery.
- New config fields — Pydantic model in `core.config_models`, plus a line with its default value in `resources/templates/.dd-config.yaml.j2`, plus a test that sets the knob. `tests/test_core/test_config_behavior.py` fails for a leaf field that no test outside the schema and template test modules (`_SCHEMA_TEST_MODULES`) names, and `tests/test_core/test_config_template.py` fails for a field missing from the template. A field left out of the template on purpose goes in `_UNTEMPLATED` or under a path in `_UNTEMPLATED_UNDER`, and a value the template shows that is not the default goes in `_SHOWN_NOT_DEFAULT`, each with a reason. `extra="forbid"` is strict.
- New plugin — see [extending.md](extending.md) and "Plugins" below.

### Plugins

`source/daily_driver/plugins/` holds feature slices that core wires through a static registry — no runtime discovery. `job_search` is the one shipped plugin; its config, CLI, scraper sources, scheduler, and doctor checks all live under `plugins/job_search/`.

- **Registry.** `plugins/__init__.py` exposes `PLUGINS: tuple[Plugin, ...]`, listed explicitly. `_validate_registry` runs at import and `find_spec`-checks every declared hook module (command, scheduled-jobs builder, doctor checks, package-data sources) so a typo'd path fails at startup, not on first use.
- **Contract.** `plugins/_base.py:Plugin` is a frozen dataclass describing a plugin without importing its implementation. Fields: `name` (plugin key and `plugins.<name>` config namespace); `command_name` / `command_module` / `command_help` (CLI verb, lazily imported on dispatch); `config_model` (a `BaseModel` validating the plugin's `plugins.<name>` config namespace); `scheduled_jobs_builder` (dotted path to `build_scheduled_jobs(ctx)`); `launchd_labels` (every launchd label the plugin manages: swept on `scheduler uninstall`, removed by a full `scheduler install` while the plugin is off or the run is turned off); `doctor_checks` (dotted path to `run_checks(workspace)`); `tasks` (tuple of `Task`, the AI tasks the plugin hands to a provider; see "AI providers"); `tracker_statuses` (recommended statuses for each tracker category the plugin owns); `help_topics` (tuple of `HelpTopic`, extra `help` topics); `date_consumers` (flags to list in `help dates`); `removed_settings` (settings the plugin used to read, with what to do instead); `init_flag_help` (help for the `init --<name>` flag that switches the plugin on; empty means no flag); `package_data_dirs` (tuple of `PackageDataDir`, the slash-command / agent `.md` dirs rendered into the workspace `.claude/` tree).
- **Plugins are opt-in per workspace.** `plugins.enabled_plugins(config)` is the one on/off answer: a plugin is on when its `plugins.<name>` block exists and does not set `enabled: false`. `core.scheduler`, `core.doctor`, `core.generate`, `core.version_stamp`, and the plugin-command dispatch in `cli/cli.py` all ask it (importing lazily so core stays import-light). A full `scheduler install` also removes the launchd agents of plugins that are off. `PluginsConfig` (in `plugins/config.py`) is assembled from `PLUGINS` so the root `Config` carries no hardcoded plugin namespace; it is `extra="forbid"`, matching the strict root.
- **Package-data extension point.** A plugin that ships slash-commands sets `package_data_dirs`; `core.generate` appends them to core's baseline (`commands/daily-driver`, `agents/daily-driver`) when the plugin is on and applies the same SHA-256 manifest + stale-removal per dest. A `commands/...` dest is also written under `.opencode/` in opencode's format. `job_search` ships none (`package_data_dirs = ()`); its prompt content is `{% if "job_search" in plugins %}` sections inside the core prompts. The path is exercised by a synthetic-plugin test.
- **Config template.** `resources/templates/.dd-config.yaml.j2` is hand-written for users. Each plugin's `plugins.<name>` section, and any core setting only that plugin uses, sits inside a `{% if "<name>" in plugins %}` block, so `init` writes it only for chosen plugins. Every value in it is live and equals the default; the code keeps the defaults, and the template only shows them. `tests/test_core/test_config_template.py` fails when a value differs from its default, a model field is missing from its path in the template, or a job-only setting shows without job search. A field left out on purpose goes in that test's `_UNTEMPLATED` set, or under a path in `_UNTEMPLATED_UNDER`, with a reason. A block whose default is null, such as `plugins.job_search.locations`, stays `null`: an empty block is not the same as no block. `ai.providers` shows only `claude` with the core tasks, and `plugins.job_search.tasks` shows `fit_notes: claude`; a test checks that both route each task as no entry does.

## Common mistakes

| Mistake | Fix |
| --- | --- |
| Business logic in `cli/commands/*.py` | Move to `core/<name>.py` |
| `subprocess.run(...)` in `core/` or `cli/` | Add a wrapper in `integrations/` |
| Reading/writing YAML without `file_lock` | Always guard with `core.locking.file_lock(path)` |
| Adding a `.md` file under `.claude/commands/daily-driver/`, `.claude/agents/daily-driver/`, or `.opencode/commands/daily-driver/` | `doctor --fix` deletes it on regeneration and `doctor --reset` wipes those directories; put your own commands in `commands/user/` or `agents/user/` (see [`.claude/` ownership](../configuration.md#claude-ownership)) |
| Unknown keys under the config root | The load warns and ignores them, and `doctor` fails. Nest under `plugins.<namespace>:` |
| Bare `print(...)` for status text | Use `Console.info/success/warning/error` from `core/console.py` — those route to stderr. Use `Console.emit_json` for machine-readable JSON and reserve bare `print()` for single resolved paths and plain stdout text |
| `logging.getLogger(__name__)` outside `daily_driver` root | Use `dd_logging.get_logger(__name__)` so the logger is under the `daily_driver.*` namespace and inherits the configured handler |

## Common tasks

| Task | Solution |
| --- | --- |
| Access workspace | `resolve_workspace(args)` (from `cli/_common.py`) at command entry |
| Lock a file | `with file_lock(path): ...` — always read-modify-write inside the lock |
| Shell out | Add a wrapper in `integrations/`. Never `subprocess.run` from `cli/` or `core/` |
| Bundle a template | Drop into `source/daily_driver/resources/templates/`, access via `importlib.resources` |
| Add a subcommand | See [extending.md](extending.md) |
| Add a plugin | See [extending.md](extending.md) |
| Add a scraper source | See [extending.md](extending.md) |

## Dev setup and make targets

```bash
git clone https://github.com/skoonin/daily-driver.git
cd daily-driver
make setup-dev       # .venv + pip install -e .[dev] + pre-commit hooks
make test
```

| Target | Purpose |
| --- | --- |
| `make setup` | venv + editable install with dev extras |
| `make setup-dev` | `make setup` plus pre-commit hooks |
| `make test` | Full tox envlist (see `tox.ini`), matches CI |
| `make test-quick` | py311 only — fast inner loop |
| `make test-unit` / `test-cli` / `test-e2e` | Scoped suites |
| `make test-cov` | Full suite + coverage report + HTML |
| `make lint` | black, isort, flake8 (check only; mypy is `make type`) |
| `make format` | Auto-format (black + isort) |
| `make type` | mypy only |
| `make build` | sdist + wheel into `dist/` |
| `make release` / `release-ci` / `release-push` | See [releasing.md](releasing.md) |
| `make clean` / `distclean` | Remove build artifacts (and `.venv` for distclean) |

See [releasing.md](releasing.md) for the release workflow and [extending.md](extending.md) for adding subcommands, plugins, or scraper sources.

## Calendar (icalBuddy) setup

`daily-driver gather calendar` shells out to `icalBuddy` to read macOS
Calendar events. It needs three things to return data:

1. **Binary on PATH.** `brew install ical-buddy`. Check with `which icalBuddy`.
2. **Calendar access for the terminal.** macOS gates Calendar access per parent process. Open *System Settings -> Privacy & Security -> Calendars* and toggle on the terminal you launch `daily-driver` from (for example Terminal or iTerm2). The first run after granting access may require restarting the terminal. Known issue: this step may not be enough in the Visual Studio Code (VS Code) terminal on recent macOS, and a tested fix is not available yet; see [troubleshooting.md](../troubleshooting.md#calendar-events-are-missing-in-vs-code).
3. **icalBuddy config file** (optional but recommended). Without one, icalBuddy reads all calendars, including spammy subscribed ones. Create `~/.icalBuddyConfig.plist` to scope the calendars. Minimal example:

   ```bash
   /usr/libexec/PlistBuddy -c "Add :constantArguments dict" ~/.icalBuddyConfig.plist
   /usr/libexec/PlistBuddy -c "Add :constantArguments:includeCals string Work,Personal" ~/.icalBuddyConfig.plist
   ```

   List your calendars with `icalBuddy calendars` and substitute their names (comma-separated). See `man icalBuddyConfig` for the full key reference.

If `gather calendar` is silent or warns about a non-zero exit, run the underlying command directly to see the raw error — the gather code logs icalBuddy's stderr truncated to 200 characters:

```bash
icalBuddy -iep title,datetime,location -nc -nrd -b '' -df '%Y-%m-%d' -tf '%H:%M' eventsFrom:YYYY-MM-DD to:YYYY-MM-DD
```
