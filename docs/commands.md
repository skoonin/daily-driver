# Commands

`daily-driver --help` lists every subcommand except `paths`, a scripting helper that is hidden from the list but works. `daily-driver <cmd> --help` shows per-command flags. `daily-driver help [TOPIC]` is the in-CLI reference for discoverable values (statuses, categories, sources, date grammar). This page covers the non-obvious behavior that isn't in `--help`.

> For an end-user walkthrough of the daily flow, start with [usage.md](usage.md). For configuration, see [configuration.md](configuration.md).

## Global flags

| Flag | Purpose |
|------|---------|
| `-v`, `--verbose` | Increase logging detail (`-v` = INFO, `-vv` = DEBUG). Repeatable, mutually exclusive with `-q` |
| `-q`, `--quiet` | Errors only (suppresses non-error status/log output) |
| `--no-color` | Disable Rich color (markup and highlighting stay on) |
| `-w`, `--workspace PATH` | Override CWD-upward workspace discovery |

### Output streams

Daily Driver splits output across two streams:

- **stdout** — data payloads only (tables, JSON, `paths` output, summary text). Safe to pipe into `jq`, `grep`, `pbcopy`, or a file.
- **stderr** — every status line, warning, and error, plus all log output (INFO/DEBUG when `-v`/`-vv` is set).

This means `daily-driver tracker list -j | jq` and `daily-driver paths daily-plan | xargs $EDITOR` work cleanly while status messages still print to your terminal. Add `2>/dev/null` if you want to silence stderr in scripts, or use `-q` to suppress non-error chatter at the source.

`-q` and `-v` apply to both the program's own status lines and to Python logger output; the two are aligned so a single flag controls verbosity end-to-end.

## Short flags

Short flags follow Unix conventions and are scoped per-subcommand. The mapping below covers every short flag in the CLI; `daily-driver help` is the runtime equivalent.

Reserved (do not redefine): `-h` (argparse help), `-n` (`--dry-run`), `-f` (`--force` on `init`), `-v`/`-q` (verbosity).

| Subcommand | Long flag | Short |
| --- | --- | --- |
| (global) | `--workspace` | `-w` |
| `init` | `--force` | `-f` |
| `doctor` | `--json` | `-j` |
| `tracker add` | `--category` | `-c` |
| `tracker add` | `--title` | `-T` |
| `tracker add` | `--status` | `-s` |
| `tracker add` | `--tags` | `-t` |
| `tracker add` | `--link` | `-l` |
| `tracker add` | `--note` | `-N` |
| `tracker add` | `--due` | `-d` |
| `tracker update` | `--title` | `-T` |
| `tracker update` | `--status` | `-s` |
| `tracker update` | `--tags` | `-t` |
| `tracker update` | `--link` | `-l` |
| `tracker update` | `--note` | `-N` |
| `tracker update` | `--due` | `-d` |
| `tracker prune` | `--category` | `-c` |
| `tracker prune` | `--status` | `-s` |
| `tracker prune` | `--dry-run` | `-n` |
| `tracker prune` | `--json` | `-j` |
| `tracker show` | `--json` | `-j` |
| `tracker list` | `--category` | `-c` |
| `tracker list` | `--status` | `-s` |
| `tracker list` | `--tag` | `-t` |
| `tracker list` | `--json` | `-j` |
| `tracker follow-ups` | `--json` | `-j` |
| `tracker stats` | `--json` | `-j` |
| `status` | `--json` | `-j` |
| `focus status` | `--json` | `-j` |
| `jobs run` | `--sources` | `-S` |
| `jobs run` | `--dry-run` | `-n` |
| `jobs run` | `--json` | `-j` |
| `jobs run` | `--skip-descriptions` | `-sd` |
| `jobs backfill` | `--dry-run` | `-n` |
| `jobs backfill` | `--json` | `-j` |
| `jobs backfill` | `--skip-descriptions` | `-sd` |
| `jobs discover-boards` | `--json` | `-j` |
| `jobs promote` | `--dry-run` | `-n` |
| `jobs status` | `--json` | `-j` |
| `jobs verify` | `--sources` | `-S` |
| `jobs verify` | `--dry-run` | `-n` |
| `jobs verify` | `--json` | `-j` |
| `jobs prune` | `--status` | `-s` |
| `jobs prune` | `--dry-run` | `-n` |
| `jobs prune` | `--json` | `-j` |
| `paths` | `--date` | `-d` |
| `paths` | `--json` | `-j` |
| `gather calendar` | `--json` | `-j` |
| `gather git` | `--json` | `-j` |
| `gather sessions` | `--json` | `-j` |
| `scheduler status` | `--json` | `-j` |
| `summary` | `--range` | `-r` |
| `summary` | `--json` | `-j` |
| `voice-update` | `--dry-run` | `-n` |
| `help` | `--json` | `-j` |

Capitals are used where a lowercase letter is already taken on the same subparser (`-T` title vs `-t` tag, `-N` note vs `-n` dry-run, `-S` sources vs `-s` status). Some long flags intentionally have no short — `--repo`, `--reason`, `--for`, `--since`, `--until`, `--older-than`, `--match`, `--detail`, `--model` — to keep the alphabet free for higher-traffic flags.

## Workspace lifecycle

### `init [PATH] [-f | --force] [--job-search]`

Scaffolds a workspace. Idempotent: re-running on the same path fills any missing artifacts and exits 0 with a `Created: ... ; Skipped: ...` summary. Static files (`context.md`, `voice-profile.md`, `.gitignore`) are only written if missing; `--force` does not overwrite them. A `README.md` that is already in the folder and that Daily Driver did not write is kept, and `init` says so; `--force` overwrites it.

- Managed files — `.claude/commands/daily-driver/`, `.claude/agents/daily-driver/`, and `.opencode/commands/daily-driver/` are generated on the first run, and again when the package version or the switched-on plugins change. Otherwise `init` reports `Generated: unchanged`. Without `--force`, regeneration follows the [`doctor --fix`](#doctor---fix----reset--j----json) rules.
- `--force` — overwrites `.dd-config.yaml` with a fresh default and rewrites the managed files. Your edits to shipped files and any file you added in the managed directories are lost. The previous config is kept as `.dd-config.yaml.bak` only while `init` runs, and is restored if `init` fails. Copy any settings you want to keep first.

Job search is off unless you pass `--job-search`. The flag writes a `plugins.job_search` block with `enabled: true`, adds the job settings to `.dd-config.yaml`, the job sections to the prompts, README and `context.md`. With job search on, the summary ends with `Job search: on`. On an existing workspace without `--force`, `--job-search` leaves `.dd-config.yaml` alone and prints how to switch job search on by hand. `--force` without `--job-search` writes a config with job search off; if job search was on, the summary says so and how to switch it on again.

### `doctor [--fix | --reset] [-j | --json]`

Runs contract + dependency checks. Every mode needs a workspace and exits 1 without one. Exit 1 on any ERROR; WARNING exits 0. See [`.claude/` ownership](configuration.md#claude-ownership) for what `doctor --fix`, `doctor --reset`, and `init --force` keep, overwrite, and delete.

- `Workspace drift` — a WARNING that shows when the managed files were generated for another package version or another set of switched-on plugins, or when a managed file is missing.
- `ai:<provider>` — one row for each provider that runs a task, with the tasks it runs (plugin tasks read `job_search.fit_notes`). For a provider that is a program, `OK` means the program is on `PATH`. For an HTTP server, `OK` means the server answers and lists the configured model. A failure is a WARNING. A provider you define under `ai.providers` that runs no task gets a WARNING. Built-in providers that run no task get no row.
- `--fix` — when `doctor` reports drift or a failed contract check, it re-renders the managed files you have not edited. That regeneration also deletes `.md` files you added to `.claude/commands/daily-driver/`, `.claude/agents/daily-driver/`, or `.opencode/commands/daily-driver/`. Separately, it runs the repair that a check carries (for example installing the Playwright browser). It prints `Action:` lines, such as `regenerated 7 files (preserved 0 user-edited)`, then the table again.
- `--reset` — rewrites every managed file, with or without drift, discarding your edits to shipped files and any file you added in the managed directories. It cannot be combined with `--fix`.
- `-j` / `--json` — emits a `{schema, data}` envelope whose `data` carries the run `mode` (`check`/`fix`/`reset`), a `checks` list (`name`, `status`, `detail`, `fix_hint`), and the overall `exit_code` (the results table is suppressed).

### `status [-j | --json]`

Tracker dashboard: setup gaps (printed first when present), totals by category/status, items stalled >14 days (non-terminal), 7-day activity. `--json` emits the full payload including a `setup_gaps` array of `{id, message}` entries detected from workspace state.

## Discovery

### `help [TOPIC] [-j | --json]`

Reference command — distinct from argparse `--help` (usage). Prints the subcommand list plus discoverable value groups in one place: tracker statuses (recommended + in-use), tracker categories (from `.dd-config.yaml`), job sources, date-spec grammar. `TOPIC` filters to a single section: `commands`, `statuses`, `categories`, `sources`, `dates`. Only the plugins that are on add to it: with job search off, and outside a workspace, there is no `jobs` command, `job` status list, `sources` topic, or `jobs prune` date flag. `--json` produces a structured payload for tab-completion or scripting.

`help` is workspace-aware but does not require one. A `--workspace` that names a folder without `.dd-config.yaml` is an error (exit 1). Without a workspace, `categories` reports a hint and `statuses.in_use` is empty. `help` still works when the settings file is not valid YAML, or when `daily_driver.output_dir` names another folder: it prints a warning and shows the values it would show without a workspace. A setting with a wrong value stops `help` with exit 1.

### `config defaults [--plugin NAME]`

Prints the settings file that `init` writes, with every setting at its default. It is the same text as a new `.dd-config.yaml`, so you can compare your file with it: `diff <(daily-driver config defaults) .dd-config.yaml`.

| Case | Settings it shows |
| --- | --- |
| `--workspace` that is not a workspace, with no `--plugin` | An error. |
| `--plugin job_search` | Core settings and job search. Repeat `--plugin` for more than one plugin. |
| In a workspace, no flag | Core settings and the plugins that are on in that workspace. |
| Outside a workspace, no flag | Core settings. |

## Tracker

YAML-backed store under `tracker.yaml` in the workspace folder. Categories are free-form: any name works with `-c`. `tracker.categories` in `.dd-config.yaml` sets `required` fields per category, and it is the list that `default_category` must name and `help categories` shows. Writes are flock-guarded.

Statuses are free-form, but `tracker add` / `tracker update` print a one-line stderr nudge for a value outside the recommended set that no other entry uses. Spelling is normalized (case-folded, underscores/spaces to hyphens), so `Ruled_Out` and `ruled-out` are one status and neither warns.

- Default recommended set: `open`, `in-progress`, `blocked`, `done`, `ruled-out`.
- The `job` category uses the job-search lifecycle instead: `found`, `pending`, `skipped`, `applied`, `interviewing`, `rejected`, `dropped`, `closed`.
- Extend the set with `tracker.extra_statuses`; a status listed there does not warn.

### `tracker add --category CAT --title TEXT [flags]`

| Flag | Description |
| --- | --- |
| `--status STATUS` | Initial status |
| `--tags a,b` | Comma-separated tags |
| `--link URL` | Related URL |
| `--note TEXT` | Free-text note |
| `--next-action TEXT` | Next action |
| `--due YYYY-MM-DD` | Due date |
| `--extra KEY=VALUE` | Repeatable; stored under entry's `extras:` block |

Required fields beyond `title` are validated per-category from config.

### `tracker update ID [flags]`

Same flags as `add`. `--note` **appends** (joined with newlines). `--tags` **replaces** the list. `--extra` **merges** into existing extras.

### `tracker delete ID`

Removes a single entry by ID. Exit 1 if the ID is unknown.

### `tracker prune [--category|--status|--older-than SPEC] [-n|--dry-run] [-j|--json]`

Bulk-delete entries matching all provided filters. At least one filter is required (no-filter prune is refused with exit 2). `--older-than` accepts `today`, `yesterday`, `week`, `month`, `quarter`, `year`, `Nd`/`Nw`/`Nm`/`Ny`, or `YYYY-MM-DD`. `--dry-run` lists candidates without deleting. `--json` emits the matched/removed entry set (`dry_run`, `removed`, `count`) in the `{schema, data}` envelope.

### `tracker show ID [--json]`

Single-entry read. Rich vertical key/value layout by default, structured JSON with `--json`. Exit 1 with a clear error when the ID is unknown.

### `tracker list [--category|--status|--tag|--since SPEC|--json]`

Filtered Rich table or JSON. `--since` accepts the same grammar as `tracker prune --older-than` and shows entries updated on or after the resolved date.

### `tracker follow-ups [--overdue] [--json]`

Entries with a `next_action` set. Entries in a terminal status (`done`, `ruled-out`, `dropped`, `rejected`, and `closed`, plus any in `tracker.terminal_statuses`) are excluded. `--overdue` filters to those with a past `due` date. Primary view for starting a day.

### `tracker stats [--json]`

Counts grouped by category and status.

## Focus

File-locked toggle that suppresses scheduled check-ins. The lock lives under `.daily-driver/state/`.

```bash
daily-driver focus on --for 90m --reason "deep work"
daily-driver focus status
daily-driver focus off
```

`--for` is optional; when omitted, `focus.default_duration` from `.dd-config.yaml` is used (fallback `25m`). Duration grammar: `30m`, `2h`, `1h30m`, `1d`, or bare minutes. `focus status --json` emits JSON.

## Interactive launchers

The three launchers start an interactive session on the provider that runs the `interactive` task. The default provider is Claude Code (`claude`). To use another provider, see [`ai`](configuration.md#ai).

With the default provider, each launcher runs `claude` with the workspace as `--add-dir` and a timestamped session name. Each launcher starts a slash command. The command holds the instructions of the `work-planner` agent, then the steps of the session:

| Command | Slash command |
| --- | --- |
| `day-start` | `/daily-driver:day-start` |
| `check-in` | `/daily-driver:check-in` |
| `day-end` | `/daily-driver:day-end` |

`start` is an alias of `day-start`, and `end` is an alias of `day-end`.

A provider whose `run` template has a `{prompt_file}` placeholder, such as opencode, gets the same instructions from a file: `.daily-driver/state/prompts/<command>.md`, for example `day-start.md`. Daily Driver writes the file before each launch.

Shared flags:

| Flag | What it does |
| --- | --- |
| `--model NAME` | Model for this session. Any model name. Overrides the provider's `model`. Used by a provider whose template has `{model}`. |
| `--session-name NAME` | Name of the session. Default: the command and the date. Used by a provider whose template has `{session_name}`. |

A flag that the provider's template does not use has no effect.

`check-in` also accepts `--no-resume`. It starts a new session instead of continuing the most recent session of the workspace. Continuing is set by `ai.interactive.resume_check_in` in `.dd-config.yaml`. The default is off. Continuing needs a `resume` template on the provider.

All three launchers accept `--launch {terminal,notify}`. The scheduler uses it, because a scheduled run has no terminal.

- `terminal` opens the session in a new iTerm2 tab, or in Terminal.app when iTerm2 is not installed. It uses AppleScript.
- `notify` posts a macOS notification. A click on it opens the tab. Clicking needs `terminal-notifier`; without it, the notification shows the command to run.
- The scheduled plists pass `notify` for all three launchers. From the launchd background, AppleScript cannot drive the terminal; the Apple Events handshake hangs, especially on a locked screen. A notification asks you to start the session, and `terminal` runs on your click, from your own session.
- A scheduled check-in notification is suppressed while focus mode is on.

Each launcher saves the session ID and the provider name as the "most recent session" of the workspace. `resume` and a continuing `check-in` use it. A provider with no `session_id` setting gets no ID, so nothing is saved and its session cannot be resumed.

### `resume`

`resume` reopens the most recent session of the workspace through the `resume` template of the `interactive` provider. With Claude Code, that is `claude --resume <id>`. It uses the same saved session as a continuing `check-in`.

- Use it when a `day-start`, `day-end`, or `check-in` tab is closed or lost. The configured model and workspace still apply.
- It accepts `--model` and `--session-name`. It does not accept `--launch`, because it is a manual command.
- With no saved session, it exits 1 with `no prior session to resume`. Run `day-start`, `day-end`, or `check-in` first.
- When the provider of the saved session differs from the current `interactive` provider, it exits 1 and names both. Run `day-start` to begin a new session.
- When the session can no longer be resumed, the provider reports it and `resume` exits with the provider's exit code. Claude Code reports `No conversation found with session ID`.
- A provider with no `resume` template makes `resume` exit 1 and name the missing template.

## Headless AI commands

`summary` and `voice-update` run without a chat. Each prints a status line on stderr while it waits, such as `summary via claude`, with the seconds elapsed. On a terminal it shows a spinner. When stderr is not a terminal, the command prints one line at the start and one at the end. The result goes to stdout.

Each command uses the provider that is set for its task. See [`ai`](configuration.md#ai).

| Command | Task | Mode | Default time limit |
| --- | --- | --- | --- |
| `summary` | `summary` | Agent: the provider runs in the workspace and reads the files that Daily Driver lists | 900 seconds |
| `voice-update` | `voice_update` | Text: the prompt holds all the data | 180 seconds |

The time limit is the first of these that is set: `--timeout`, the provider's `timeout`, then the default in the table. On a timeout, the message names the task, the provider, and the limit. It also names both ways to raise the limit.

### `summary --range SPEC`

Writes a period summary and copies it to the clipboard. Daily Driver finds the daily plans, daily notes, and the tracker for the range, and lists those files in the prompt. The provider reads the files itself. When the range has no daily notes, plans, or tracker, the command prints a note on stderr, makes no AI call, and exits 0.

| Flag | Notes |
| --- | --- |
| `--range SPEC` | Required. `today`, `yesterday`, `tomorrow`, `week`, `month`, `quarter`, `year`, a count such as `7d`, `2w`, `3m`, or `1y`, `YYYY-MM-DD`, or `YYYY-MM-DD:YYYY-MM-DD` |
| `--detail low\|med\|high` | Verbosity |
| `--match KW` | Repeatable keyword filter |
| `--json` | Print the resolved range, detail level, and match filters as JSON. No AI call. |
| `--no-clipboard` | Skip `pbcopy` |
| `--model NAME` | Model for this run. Any model name. Overrides the provider's `model`. |
| `--timeout SECONDS` | Time limit. Default: the provider's `timeout`, else 900. |

The `summary` task needs a provider with an `agent` template. A provider that is an HTTP server (`base_url`) cannot run it. Daily Driver reports this when it reads the config.

### `voice-update --from PATH [PATH ...]`

Updates `voice-profile.md` in the workspace folder from writing samples. It runs the `voice_update` task. Default `--append` merges new observations into the profile by section, preserving existing text; `--replace` rewrites the whole profile from scratch. Each write saves the previous file as `voice-profile.md.bak`.

| Flag | Notes |
| --- | --- |
| `--from PATH [PATH ...]` | Required. One `--from` takes one or more files or directories; repeating the flag keeps only the last one |
| `--append` / `--replace` | Default `--append` merges new observations by section; `--replace` rewrites the whole profile |
| `-n`, `--dry-run` | Validate sources and print the target path. No AI call and no write. |
| `--no-clipboard` | Skip copying the updated profile to the clipboard |
| `--model NAME` | Model for this run. Any model name. Overrides the provider's `model`. |
| `--timeout SECONDS` | Time limit. Default: the provider's `timeout`, else 180. |

## Job search plugin

Off by default. While job search is off, and outside a workspace, `jobs` is not a command: `--help` does not list it, and running it gives the error for an unknown command (exit 2). To switch job search on, create the workspace with `init --job-search`, or add `plugins: {job_search: {}}` to `.dd-config.yaml` (if it already has a `job_search` block with `enabled: false`, remove that line instead; a second `plugins:` key would replace the block). Run `doctor --fix` as well to add the job sections to the prompts and README. `jobs run` with no site turned on under `sources` warns and still reviews the jobs that wait for a review ([usage.md](usage.md#enable-it)); the other `jobs` actions need only job search on. See [job-search.md](job-search.md).

The `jobs.csv` `Status` column shares the tracker's status machinery. The recommended job set is `found`, `pending`, `skipped`, `applied`, `interviewing`, `rejected`, `dropped`, `closed`. A freshly scraped row is `found`; a deliberately blank cell stays blank. Only `found`/`pending` rows are eligible for (re-)enrichment (`jobs run`, `jobs backfill`) — once a row moves to any other status its Fit/Notes/Remote are left alone.

- **Spelling is normalized** (case-folded, underscores/spaces to hyphens, so `Ruled_Out` becomes `ruled-out`) — spelling only, never meaning.
- **Reading never rewrites.** A row's Status is canonicalized only when that row is already being rewritten — i.e. in `jobs backfill` and `jobs prune`, which print a one-line notice when they fix spellings (`Canonicalized 3 status spelling(s) ...`). A normal `jobs run` append leaves pre-existing rows untouched.
- **Out-of-set statuses log one WARNING** naming the offending values — relevant for hand-edited cells and `backfill`/`prune` over older data, since fresh appends are always `found`.

### `jobs run [-n|--dry-run | -j|--json] [--no-enrich] [--sources LIST | --list-sources]`

Runs enabled scrapers, appends new rows to `jobs.csv`, and enriches missing fields with the provider that runs the `fit_notes` task (`claude` by default; set it with `plugins.job_search.tasks.fit_notes` — see [local-models.md](local-models.md)). Comp is filled without network cost where possible: pay-transparency text in the scraped description is parsed first (conservative — a salary-anchored, currency-marked, annual-sized figure, else the cell stays blank), and a detail page is fetched only when a row is missing a field that page can actually serve — Comp, or a description a board like Workable/Workday leaves out of its listing (fetches only ever fill blanks, never overwrite). A blank Comp that every checked source fails to fill is marked `Not listed` — so Comp reads three ways: blank (not checked yet), `Not listed` (checked, the posting states no pay), or a value. A marked row stops being re-checked; a later re-scrape or repair that finds real pay overwrites the mark. Greenhouse hosted pages are never fetched (one shared host bot-walls at run volume; the description already carries the pay text).

The run also **verifies closure** for board-backed sources (Greenhouse, Ashby, Lever, Workable, Workday): their scrapes return each company's complete listing, so a stored job absent from a successfully-fetched listing on two consecutive runs is marked `Status: closed` + `Date Closed` (the diff uses the raw pre-role-filter listing; failed, partial, or config-removed boards close nothing; only untriaged `found`/`pending` rows are touched). Closed rows are archived by `jobs prune` and re-surface loudly as `Reopened` if they ever re-appear. Miss counts persist in `board-diff-misses.json`.

After the new rows are enriched, the run also picks up the **backlog**: pre-existing rows that have never been enriched (empty `Date Enriched`, status `found`/`pending`; `jobs run` treats any non-blank `Date Enriched`, readable or not, as already enriched) are scored in place using their cached description from `descriptions.jsonl`, fetching a missing description from the job board first when the board serves one. New rows get fit-budget priority; the backlog consumes whatever `max_enrich_fit` budget remains, and the summary reports `Backlog: N scored, M remaining` (remaining rows are picked up by the next run or `jobs backfill`). A backlog row with no cached description whose board can't serve one (LinkedIn legacy rows, Apple) is reported as `awaiting description` and left alone — a later scrape that re-sights the job heals its description, after which it scores normally. Backlog rows keep their position in `jobs.csv` and are not counted in `new_jobs`; the manifest reports them under `backlog_enriched` / `backlog_remaining`.

- `--dry-run` — print matches without writing.
- `--no-enrich` — append scraped rows but skip enrichment (detail pages and fit/notes), including the backlog pass. Fast and cheap; descriptions captured at scrape are still saved, so a later plain `jobs run` (or `jobs backfill`) finishes those rows.
- `-sd` / `--skip-descriptions` — don't fetch missing descriptions this run: detail pages are fetched for Comp only, and description-less backlog rows stay unscored.
- `-S` / `--sources a,b,c` — override the enabled set for one run. `--list-sources` prints the names and exits.
- `-j` / `--json` — emit the run manifest (`jobs-last-run.json`) to stdout after the run, wrapped in the standard `{"schema": 1, "data": <manifest>}` envelope (read e.g. `.data.new_jobs`), with the live progress block suppressed and diagnostics on stderr so stdout stays clean for `jq`. Mutually exclusive with `--dry-run` (rejected with exit 2). An interrupt still emits the manifest (exit `130` / `143`); an unreadable manifest emits `{"schema": 1, "data": null}`.
- `.data.sources_degraded` — distinct from `.data.sources_failed`: a source that returned partial or empty-after-failures results is tracked as degraded rather than failed. Its rows are kept and the exit code is unchanged, but it is listed under `sources_degraded` in the manifest and called out in the run summary, so a quietly thin scrape is visible without being treated as an outright failure.
- `.data.saturated_queries` — queries that returned their full result cap, meaning the window held more matches than the run saw. Each entry carries `source`, `query`, `returned`, `requested`, and `kind` (`cap` = the configured per-query cap truncated the results — raise `scraper.max_results` or split the term; `plateau` = LinkedIn's ~100-per-IP rate-limit wall stopped a larger request). Also covers a Workday board that exhausts the page ceiling and an Apple search whose scroll cap kept yielding new rows. The run summary prints a `Saturated` warning line per affected source, so incomplete coverage is never silent.
- **No description, no score.** A row with no obtainable description (e.g. a signup-walled LinkedIn posting) is left un-scored — blank Fit and blank Notes — rather than guessed at, and the count is called out in the run summary. When the board serves descriptions on its job pages (Workable, Workday, and other JSON-LD boards), the next `jobs run` or `jobs backfill` fetches the missing description and scores the row. When it doesn't (a signup-walled LinkedIn posting, Apple), delete the row from `jobs.csv`; the next `jobs run` re-scrapes it fresh.
- **An enabled board source with nothing to scrape logs a warning and moves on**, rather than failing the run: a Greenhouse/Ashby/Lever source with no boards pinned in config and an empty (or never-run) `discover-boards` cache scrapes zero boards for that platform this run. `daily-driver doctor` reports the same gap as a WARNING (`Job boards`) with a `daily-driver jobs discover-boards` fix hint.

**Editing `jobs.csv` while it runs.** You can edit the file during `jobs run` and `jobs backfill`. A save changes only the cells the program has a new value for, and a cell you edited in the meantime keeps your text. All other cells, including user-added columns and dates the program cannot read, stay as typed. A row you delete stays deleted. A save may move your columns: the program writes its own column order and puts added columns last. If `jobs.csv` is missing when the program saves, the save fails instead of creating a partial file. The program finds a row by its `Link` (or company and role when `Link` is blank; rows that share a `Link` are told apart by company and role), so changing that value discards the pending results for the row. Write dates as `YYYY-MM-DD` (`Date Enriched` holds a timestamp that the program writes). A date that is not in ISO 8601 form, such as `12/3/2026`, is left as typed, treated as empty, and logged as a warning that names the row and column. If the file loses its `Link` column, for example after a save with semicolons, the save fails and the file is not changed. Save your editor's changes against the latest file: an editor that overwrites the whole file from an older copy still undoes the program's writes.

**Resilience.** `jobs run` writes as it works, so an interrupt keeps what finished:

- Each source appends as it completes. LinkedIn and Indeed (the multi-hour sources) checkpoint after every finished search unit (one search term × country), and the board-backed sources (Greenhouse, Ashby, Lever, Workable, Workday) checkpoint after every finished board — so a crash deep into a multi-hour scrape or a discovery-scale board walk loses at most the one in-flight unit. Fast single-call sources (RemoteOK, the HN sources, WeWorkRemotely, Apple) append once on finish; their loss window is seconds.
- Enrichment rewrites the file after each phase and periodically within the long LLM phases.
- Ctrl-C or a scheduled `SIGTERM` drains gracefully: each running source finishes its current unit, its rows are deduped and appended, and the run exits. An interrupt during scraping skips enrichment (fill with `jobs backfill`); during enrichment it loses at most the last save window. A second Ctrl-C quits immediately.
- Exit codes: `0` when every source succeeded and saves were clean; `1` when any source failed or persistence degraded (even if the final save recovered the data); `130` for `SIGINT`, `143` for `SIGTERM`.

**Sources.** `apple`, `ashby`, `greenhouse`, `hn_jobs`, `hn_who_is_hiring`, `indeed`, `lever`, `linkedin`, `remoteok`, `weworkremotely`, `workable`, `workday`. `linkedin` and `indeed` are site-named selectors (`-S linkedin` or `-S linkedin,indeed`); each enabled site is fetched separately, under its own progress row, retry, and failure isolation. `daily-driver help sources` lists them at runtime.

**Live display.** On a TTY, `jobs run` pins a display at the bottom: a `Scraping sources` header bar (green ok / red failed) with one bar per source, then an `Enriching jobs` group. Each source reports against its natural unit, stays pinned at its result, recolours into a found/new/already-in-csv/skipped breakdown on finish, and the run ends with a reconciling `Completed:` line. `-q` suppresses the display; `-v`/`-vv` only change how much scrolls above it. Non-interactive output (cron, launchd, pipes) falls back to plain lines.

> **VS Code integrated terminal**: a frozen copy of the live block left in scrollback is VS Code's DOM renderer mishandling scroll-region repaints, not the program. Set `terminal.integrated.gpuAcceleration` to `"auto"` (or `"on"`) to fix it. iTerm2 and tmux are unaffected.

### `jobs backfill [-n|--dry-run] [--limit N] [--force-update] [--cooldown DURATION|missing] [-sd|--skip-descriptions] [-j|--json]`

Re-enriches empty fields (Fit, Notes, Comp) on existing rows without scraping. Shares the `jobs run` enrichment driver: a `Job backfill` live progress block, the fit/notes coordinator under one concurrency cap, periodic saves every ~25 results, and the reachability check of an HTTP provider (LM Studio, ollama). Comp fills from the cached description at no LLM or network cost wherever the description states a pay range, and a row missing its description fetches it from the job board when the board serves one (disable with `-sd`). Blank Comps get checked: filled when a source states pay, marked `Not listed` when the sources are exhausted. A failed fetch never marks, and a response that doesn't look like a real job posting (auth wall, bot challenge) counts as failed — the row stays blank and retries next run.

- Only rows in the active funnel (`found` or `pending`) are ever (re-)enriched; a triaged status (`applied`, `interviewing`, `rejected`, `dropped`, `closed`, `skipped`) or a blank status is always left untouched. Fit and Notes are one combined need, since a single call fills both.
- `-n` / `--dry-run` — would-enrich counts, no LLM calls, no writes.
- `--limit N` — cap LLM spend by bounding the fit/notes budget at `N` (minimum 1; default: the configured per-phase cap).
- `--force-update` — re-enrich every eligible row and OVERWRITE its existing Fit, Notes, and Remote, instead of the default fill-missing-only behavior, and re-derive Comp from the cached description wherever it parses to a different value (an existing Comp is never blanked, only replaced). Still bounded by `--limit` and the cooldown below.
- `--cooldown DURATION|missing` — only meaningful with `--force-update`: skip rows re-enriched within this time, such as `24h` or `30m`, so an interrupted force-update resumes instead of restarting from the first row. Defaults to the config `plugins.job_search.enrichment.backfill_cooldown` (normally `24h`); `0` disables the cooldown (re-enrich every eligible row every time), and `missing` re-enriches only rows with no enrichment timestamp yet. The cooldown governs the LLM fit/notes pass only; the no-cost Comp fill/repair runs regardless.
- `-sd` / `--skip-descriptions` — don't fetch missing descriptions: descriptions stay cache-only and the detail phase fills Comp alone.
- `-j` / `--json` — emit the completion summary (`rows`, `skipped`, `needs_before`, `needs_after`, `enriched`, `comp_filled`, `comp_repaired`, `comp_not_listed`, `descriptions_filled`, `elapsed_seconds`; `dry_run` adds `fit_cap`, `comp_needs`, `comp_check_needs`, and `description_needs`) in the `{schema, data}` envelope, with the live progress block suppressed.
- A pre-mutation backup lands under `backups/` only when a write actually happens, so a no-op backfill (e.g. the model server is down) leaves `jobs.csv` untouched and writes no backup.
- Ctrl-C or `SIGTERM` saves partial progress and names the backup (`130` / `143`).

Unlike `jobs run`, backfill holds the jobs lock across its whole read -> enrich -> rewrite window, so no other `jobs` command writes the file meanwhile. Hand edits made during a backfill are kept, as described under `jobs run`.

### `jobs promote URL-OR-COMPANY [-n|--dry-run]`

Promotes a `jobs.csv` row into a tracker `job` entry once it needs active driving (interviews, follow-ups). The tracker drives work (follow-ups, day-start planning); `jobs.csv` is the discovery / triage record; promotion is the explicit, never-automatic bridge.

- **Selector**, resolved in order: exact match on the row's Link URL (primary), then an unambiguous case-insensitive Company substring. No match or more than one lists candidates and exits `1` — pass the full Link URL to disambiguate.
- **New entry**: category `job`, titled `<Company> -- <Role>`, with the job URL as both `link` and an `extras` key (with `company`, `role`, `source`). The success line names the status (`Promoted job-001 [applied]: ...`).
- **Status** carries through from the row when it is a recognized job status; a blank or out-of-set status falls back to `applied`, with a one-line warning naming the substitution.
- **Idempotent**: the `extras` URL is the durable key, so promoting the same URL twice reports `already promoted as <id>` and exits `0`. A row with no Link falls back to a weaker `(company, role)` key, noted in the success line as `(row has no Link)`.
- **Never mutates `jobs.csv`** — `promote` only writes the tracker. `-n` / `--dry-run` prints the entry that would be created and writes nothing.

### `jobs discover-boards [--full] [-j|--json]`

Sweeps the ATS slug universe — every known Greenhouse, Ashby, and Lever board slug, seeded from the job-board-aggregator project's published lists (~8.3k + ~3.1k + ~4.4k slugs, refreshed daily upstream and cached locally under the workspace state dir for offline reuse) — probing each board's public titles listing and recording boards with at least one role-matching title in a per-platform sweep cache. Matched boards feed `jobs run` automatically: each run scrapes the union of the matched cache and your hand-pinned `*_boards` config entries, minus the per-platform `exclude_boards` blocklist — so discovery never requires a config edit, and a noisy or broken board is silenced by excluding it rather than curating the whole universe.

- **On-demand and long-running.** A first full sweep probes thousands of boards at per-platform worker caps (greenhouse 30, ashby 5, lever 30) with jittered pacing and takes tens of minutes; that is why it is a separate command, not part of `jobs run`. Ashby rate-limits aggressively, so a heavily rate-limited Ashby pass (5 workers, up to 30s backoff per retry, each wait spread randomly upward — up to double its length but never past the 30s cap — so throttled workers do not retry in step) can stretch well past that estimate — affected slugs surface as transient failures and retry next sweep. Later sweeps are incremental by default: slugs never probed before (new upstream additions, and transient failures from earlier sweeps), plus slugs last probed more than `discovery.reprobe_days` ago.
- **Stale boards are re-probed.** A board that dies after it was matched would otherwise stay in the scrape list forever, because only never-probed slugs were candidates. Re-probing on an age threshold retires it into the dead cache during a normal sweep, so `--full` is no longer needed for routine cleanup. At most `discovery.max_reprobe_per_sweep` boards are re-probed per sweep, most-overdue first, so retirement spreads over successive sweeps instead of coming due all at once.
- **Boards that list nothing go dormant.** A board answering with zero postings for `discovery.dormant_after_empty_sweeps` probes running (default 2) has almost certainly moved to another ATS, so its re-probe cadence stretches by `discovery.dormant_reprobe_multiplier` (default 6, turning 30 days into 180) and the freed slots go to boards that actually post. This is deliberately narrower than "found no matching roles": a board listing jobs you don't match is alive and keeps its normal cadence. A single non-empty probe resets the streak, `--full` re-probes every dormant board, and a board named in your `*_boards` pins is scraped whatever discovery concluded. Set `dormant_after_empty_sweeps: 0` to turn it off.
- **Dormancy takes several cycles to show up.** The streak only advances when a board is actually re-probed, so a board needs `dormant_after_empty_sweeps` re-probes before it can go dormant — and re-probes are capped at `discovery.max_reprobe_per_sweep` per platform per sweep. On a large workspace that is weeks to months, during which the `Dormant` column correctly shows nothing. An empty column means "not armed yet", not "not working"; `--full` arms boards faster because it re-probes everything at once.
- **The sweep prints one row per platform**: `Probed`, `Matched`, `New`, `Empty`, `Dormant`, `Dead`, `Failed`. `Matched`, `Empty` and `Dormant` are running cache totals; the rest count only this sweep, and the two that are additions to the cache (`New`, `Dead`) carry a `+`. A dash means zero, so the counts that matter stand out. Anything needing action — probes that failed, or a platform swept against a cached slug list because the upstream fetch was unreachable — is called out underneath. `--json` carries every field, including the per-platform `restaled` count the table omits.
- **`--full`** re-probes every known non-dead slug now, whatever its age, so a board that stopped listing matching roles drops out of the cache immediately. Rows already in `jobs.csv` are untouched either way — board-diff closure only operates on boards actually enumerated by a `jobs run`.
- **Dead-slug cache.** A board answering HTTP 404/410 (or Ashby's unknown-org response) is recorded as permanently dead and never probed again. Rate limits, timeouts, and server errors are NEVER cached as dead — those slugs simply retry on the next sweep and are reported as transient failures.
- **Interruption-safe.** Completed probes flush periodically and on Ctrl-C/SIGTERM; rerunning continues where the sweep stopped.
- **`--json`** emits the per-platform sweep summary (universe size and source, candidates, stale re-probed, probed, newly matched, total matched, newly dead, transient failures) in the `{schema, data}` envelope.

### `jobs status [--json]`

Reads `jobs-last-run.json` and `jobs.csv` metadata. When the last run was cut short, it prints a recovery line naming the phase it reached and pointing at `jobs backfill` to finish enrichment. Below the per-status table it prints the cumulative unscored backlog — active (`found`/`pending`) rows with no `Date Enriched` yet — so a fit budget that cannot keep up with inflow is visible before the review queue starves (`--json` key: `unscored_backlog`). The count includes rows with no cached description; `jobs backfill` (or the next run) can now fetch one when the board serves it, but rows on boards that don't (LinkedIn legacy, Apple) only heal via a re-scrape — so it is an upper bound on the run summary's `Backlog: N remaining`. When a discovery sweep has run, a `Discovered boards` section shows per-platform matched-board counts, slugs swept, and the last sweep date (`--json` key: `discovery`). Any platform with slugs that have never been probed also reports that count: those boards cannot be scraped at all, so an interrupted or never-run sweep silently shrinks coverage. `jobs run` reports the same figure in its summary.

A missing `jobs.csv` only fails (exit 1) once a run history exists — a workspace that ran before and then lost the file would otherwise report zero counts indistinguishable from a workspace that legitimately has no jobs. A workspace that has never scraped has no `jobs.csv` by definition, so `jobs status` reports zero counts and exits 0 there instead.

### `jobs verify [--reverify-days N] [--unverified-age-days N] [-S|--sources LIST] [--limit N] [-n|--dry-run] [-j|--json]`

URL-checks stale untriaged rows from the sources board-diff cannot cover — LinkedIn, Apple, We Work Remotely, RemoteOK, and HN Jobs rows with real external URLs (board-backed rows are re-verified for free by each run's full listings). A row is due when its last affirmative liveness evidence (`Date Verified`, falling back to `Date Found`) is at least `--reverify-days` old (default: `plugins.job_search.verify.reverify_days`, 7). Each source has its own closed detector: a clean 404 or an explicit closed marker ("No longer accepting applications", "This job post is closed", a delisting redirect, Apple's job-details API 404) closes the row; anything ambiguous — bot walls, timeouts, unexpected statuses — is `unknown` and never closes. Live rows refresh `Date Verified`; closed rows get `Status: closed` + `Date Closed` + a Notes annotation and later archive via `jobs prune`. If every checked row of a source reads closed across a real sample (10+), the source is flagged suspect and none of its closures apply — a page redesign must not mass-close live jobs; the discarded rows are listed in the output and the manifest for a by-hand check.

Rows with **no URL to check** — Indeed (bot-walled) and HN Who's Hiring (comment permalinks never 404), plus HN Jobs rows whose URL fell back to an HN permalink — close by age instead: once their last affirmative liveness evidence (`Date Verified`, which scrape re-sightings keep refreshing, else `Date Found`) is `--unverified-age-days` old (default: `verify.unverified_age_days`, 30) they close as `age-unverified`, a label honest about the weak evidence. A row a recent run re-sighted is never age-closed, and like every verification closure, an age-closed job a scrape re-finds reopens loudly.

`-S|--sources` takes a comma-separated list (same shape as `jobs run -S`) validated against the verifiable sources (exit 2 on anything else; board-backed sources are covered by `jobs run`, not here). `--limit N` bounds the URL probes only, spending them on the stalest evidence first — age closures need no probe and are not capped (preview the full set with `--dry-run`). The report lands in `jobs-last-verify.json` (self-describing: it records the `reverify_days`/`unverified_age_days`/`limit`/`sources` that shaped the run) and surfaces in `jobs status`, including a suspect-detector warning. Requests pace per host with `enrichment.detail_delay_seconds`.

A missing `jobs.csv` fails outright (exit 1) instead of reporting nothing due for verification — a workspace pointing at the wrong path would otherwise look identical to one with nothing to check.

### `jobs prune [--older-than SPEC] [--status STATUS]... [--min-fit N] [-n|--dry-run] [-j|--json]`

Moves stale rows from `jobs.csv` to `jobs.archive.csv`. Archived rows suppress re-discovery by WHY they left: user-triaged rows (dropped/rejected/skipped) never return (URL blocked forever; company+role blocked for 45 days so a re-posted role eventually resurfaces), while verification-closed rows (`Status: closed`) stay re-discoverable — a re-scraped closed job is re-added and announced as `Reopened`. `--older-than` defaults to `14d` and accepts the same grammar as `tracker prune --older-than`; the comparison is strict, so `14d` archives rows older than 14 days and keeps one dated exactly 14 days ago. `--status` is repeatable; default targets are `dropped`, `rejected`, `closed`, `skipped`. To prune stale in-progress rows, pass the real statuses, e.g. `--status applied --status interviewing`. `--json` emits the candidate/archived set (`dry_run`, `candidates`, `archived`) in the `{schema, data}` envelope.

A missing `jobs.csv` fails outright (exit 1) instead of reporting no rows match prune criteria — a workspace pointing at the wrong path would otherwise look identical to one with nothing to prune.

**The two channels age on different columns**, because they ask different questions:

| Channel | Question | Ages from |
|---|---|---|
| Status (`--status`) | How long has this decided row sat in the file? | `Date Found` |
| Fit (`--min-fit`) | Is this unreviewed low scorer also dead? | `Date Verified`, else `Date Found` |

The status channel must not read `Date Verified`: every run re-stamps it to today for any row still posted, so a job you rejected months ago stayed in `jobs.csv` for exactly as long as its posting stayed live. A row with a blank `Date Found` cannot be aged and is kept rather than falling back to that column.

`--min-fit N` adds a second selection channel for the untriaged bulk of the file, which no status filter reaches: rows with `found` or blank Status scoring below N are archived too. It never touches a row you have acted on, whatever its score, and never touches an unscored row — absence of a score is not a low score. Both channels are gated by `--older-than`, so a low-fit row confirmed live recently stays. The dry-run table gains a Fit column when this flag is used.

## Scheduler (macOS)

`scheduler {install,uninstall,status}` manages launchd plists.

### `scheduler install`

Renders launchd plists into `~/Library/LaunchAgents/` and `launchctl load`s them. Reads `schedule:`, `scheduler:`, and each plugin's own schedule from `.dd-config.yaml`. Defaults: check-in at 11:00 and 15:00. day-start and day-end are installed only when `schedule.day_start` / `schedule.day_end` are set; they have no default time. With job search on, it also installs jobs at 07:00 and board discovery at 23:59 on Saturday and Tuesday; their settings are in `plugins.job_search.scheduler`. A full install (no job names) also removes the agent of every run that is turned off: `enabled: false`, no time, or a plugin that is off. It lists them under "Removed launchd agents (turned off in .dd-config.yaml)". While job search is off, `jobs` and `jobs-discover` are unknown job names. `scheduler status` shows such leftover agents as `yes, turned off`. Idempotent.

Pass one or more job names to install only those, e.g. `scheduler install checkin day-start`. A job is named by its short form (`checkin`, `day-start`, `day-end`, `jobs`, `jobs-discover`) or its full launchd label (`com.daily-driver.checkin`). With no names, every configured job is installed. Naming an unknown job, or a known job that is turned off, is an error rather than a silent no-op.

Session jobs fire through the launchers' `--launch` modes (see [Interactive launchers](#interactive-launchers)): day-start, day-end, and check-in all post a clickable notification that opens the session on click (check-in's is suppressed during focus mode). The jobs scrape and the board sweep run headless.

`jobs-discover` runs `jobs discover-boards` on its own cadence rather than as part of the scrape: the board universe turns over far more slowly than postings do, launchd takes a single command, and a sweep that hangs must not block the scrape. Schedule it to land the day before a scrape. Without it, nothing ever refreshes the board list — `jobs run` keeps scraping whatever the last manual sweep found, and reports how many slugs remain unprobed.

Every job fires daily unless narrowed with a `days` key: `"daily"` (default), `"weekdays"`, or a list of day names (e.g. `[sun, wed]`). `scheduler.checkin.days`, `plugins.job_search.scheduler.run.days` and `plugins.job_search.scheduler.discovery.days` scope those jobs; `schedule.days` applies to both day-start and day-end. Example:

```yaml
schedule:
  day_start: "09:00"
  day_end: "18:00"
  days: weekdays
scheduler:
  checkin:
    times: ["14:00"]
    days: weekdays
plugins:
  job_search:
    scheduler:
      run:
        time: "23:59"
        days: [sun, wed]
```

### `scheduler uninstall`

`launchctl unload` + delete plist. Pass one or more job names (same short-name or full-label forms as `install`) to remove only those, e.g. `scheduler uninstall checkin`. While job search is off, its job names are valid only while their agent is still installed. With no names, every known agent is removed. The state mirror under `.daily-driver/state/launchd/` is cleaned up alongside — the whole directory on a full uninstall, or just the named plists on a selective one.

### `scheduler status [--json]`

Lists configured jobs and whether each plist is currently installed in `~/Library/LaunchAgents/`.

## Calendar (macOS)

### `calendar sync`

Writes today's plan time blocks into a local macOS Calendar so the day's agenda shows up alongside the rest of your calendar. The source is the day's plan: each `plan_items[]` entry whose `time_block` is an `HH:MM-HH:MM` range becomes one calendar event. With [`plan_style: priorities`](configuration.md#plan_style), only appointments have a `time_block`.

- **macOS-only and opt-in.** Sync is a clean no-op unless `calendar.sync_enabled: true` is set in `.dd-config.yaml` (see [configuration.md](configuration.md#calendar)). Events are written to the calendar named by `calendar.plan_calendar_name` (default `Daily Plan`), which must already exist in Calendar.app.
- **Idempotent.** Each event is tagged `daily-plan:<date>`; re-running for the same day removes that day's existing tagged events and rewrites them, so editing the plan and syncing again replaces — never duplicates — the day's blocks.
- **Best-effort.** A missing calendar, a non-macOS host, or a denied permission prompt degrades to a clean no-op (exit `0`) with a one-line stderr notice — it never aborts the day-start flow.

## Scripting helpers

### `paths <kind> [--date YYYY-MM-DD] [--previous] [--json]`

Prints a resolved workspace path. Kinds: `root` (the workspace folder), `state`, `ephemeral`, `tracker`, `daily`, `daily-plan`, `daily-notes`, `daily-state`. `--json` emits all paths at once, including the `tracker` key (`tracker.yaml`).

`paths daily-notes --previous` prints the latest notes file dated before `--date` (default today), however old it is. `day-start` uses it to carry work forward. When there is none, it prints nothing to standard output and exits 0. `--previous` is a usage error with any other kind or with `--json`.

### `gather {calendar,git,sessions} [--since|--until|--json]`

Structured external state readers. `gather git` also accepts `--repo PATH`; without it, repos are discovered under `gather.git.search_paths` from `.dd-config.yaml` (falling back to the current working directory).

`gather sessions` lists the AI sessions that overlap the window. A session counts when it started before `--until` and was last active on or after `--since`. The default window runs from the start of yesterday to the start of tomorrow, the same as `gather git`. `--since` and `--until` take the dates that `daily-driver help dates` lists.

| Source | Where it reads | Notes |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl`, or `$CLAUDE_CONFIG_DIR/projects` when that variable is set | The title is the custom title of the session, else the AI-generated title. |
| opencode | `opencode api GET /api/session?parentID=null` | Returns the top-level sessions of every opencode project. Skipped without a message when opencode is not installed. If the call fails, a warning is logged and the Claude Code rows still show. |

- The command lists every session from every project. No setting limits it.
- Text output has one line per session, newest activity first: time span, tool, folder, and title (`(untitled)` when the session has none). `(no sessions)` shows when the list is empty.
- `--json` prints `{"schema": 1, "data": {"sessions": [...], "count": N}}`. Each session has `tool`, `id`, `started`, `updated`, `directory`, `title`, and `path`. `path` is the Claude Code transcript file, and `null` for opencode.
- `day-start` runs it with the default window. `day-end` and `check-in` run it with `--since today`.

## See also

- [usage.md](usage.md) — end-user walkthrough.
- [configuration.md](configuration.md) — `.dd-config.yaml` reference.
- [cli-tree.md](cli-tree.md) — at-a-glance command tree.
