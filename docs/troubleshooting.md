# Troubleshooting

> See also: [usage.md](usage.md) for the day-to-day flow.

## Start with `-v` or `-vv`

Most "why did it do that?" questions answer themselves with a more verbose re-run. Verbose output goes to stderr, so it does not corrupt piped data.

In a terminal, `jobs run` pins a live progress display at the bottom ("Scraping sources" and "Enriching jobs" groups, per-source bars that stay pinned at their final result, and a `Completed:` reconciling line). The bars persist at the default level, `-v` and `-vv`; `-q` hides them. `-v` or `-vv` add timestamped logs that scroll above them — that log stream is what you want when debugging. The live display falls back to plain lines automatically when output is piped, run under cron/launchd, or on a terminal that doesn't answer the cursor-position query.

```bash
daily-driver jobs run -v               # INFO: per-source progress, enrichment counts
daily-driver jobs backfill -vv         # DEBUG: per-job prompts, AI responses, write decisions
daily-driver gather calendar -vv       # DEBUG: resolved since/until window
```

Read these lines first when filing a bug or before deeper digging:

- `-v` is enough to see which scraper produced zero rows, how many jobs were filtered by location, how many were eligible for enrichment, and the final `done: X enriched, Y failed, Z skipped` line.
- `-vv` adds the prompt sent to the AI provider, the raw response, the parsed values, and whether each field was actually written (`wrote_fit=true/false`). This is the layer to use when a job review call "succeeds" but the column stays empty.

If a script that consumes Daily Driver output starts misbehaving, run it without `-q` first — quiet mode hides warnings that often explain the issue (e.g. config drift, unknown statuses).

## `doctor` reports ERROR

Run `doctor --fix` first — it regenerates the drifted managed files (`.claude/commands/daily-driver/`, `.claude/agents/daily-driver/`, `.opencode/commands/daily-driver/`, and the workspace `README.md`), restores managed files you may have deleted, and resolves most "missing file" errors. If an error row names a missing Python package (`dep:pydantic`, `dep:pyyaml`, `dep:rich`, `dep:jinja2`), install it and re-run. A provider whose program is missing, or whose model server does not answer, shows as an `ai:<provider>` WARNING.

```bash
daily-driver doctor
daily-driver doctor --fix       # fixable drift only
daily-driver doctor --reset     # overwrite all managed files, including your edits
```

`doctor` needs a workspace in every mode (exits 1 otherwise).

## Workspace drift (WARNING, not ERROR)

The managed files were generated for a different package version, a different set of plugins, or a different `plan_style`. A plugin switch reads `plugins changed (none -> job_search)`, and a `plan_style` change reads `plan_style changed (schedule -> priorities)`. Run `daily-driver doctor --fix`. After a plugin switch, also run `scheduler install` if you use the scheduler.

`doctor --fix` keeps your edits to shipped files. It deletes `.md` files you added to `.claude/commands/daily-driver/`, `.claude/agents/daily-driver/`, or `.opencode/commands/daily-driver/`. It also replaces the allow rules saved in `.claude/settings.local.json`. Keep your own commands in `.claude/commands/user/`. See [`.claude/` ownership](configuration.md#claude-ownership) for what `init` and `doctor` keep, overwrite, and delete.

## Warning: "ignoring" a setting

Daily Driver ignores a setting in `.dd-config.yaml` that it does not recognize, and keeps running. The warning names the setting and says what to do. `daily-driver doctor` fails until the setting is gone.

- A spelling mistake: correct the setting. Until you do, Daily Driver uses the default.
- A setting that was removed: delete it and the indented lines under it, then make the change the warning names.

A value of the wrong type still stops every command, because Daily Driver has no value to use. So does a `daily_driver.output_dir` that is not `.`: move the files from that folder into the workspace folder, then delete the section.

| Removed setting | What to do |
| --- | --- |
| `user_profile` | Put your background in `context.md`. |
| `recurring_tasks` | List recurring tasks under `## Recurring Tasks` in `context.md`. |
| `claude.resume_check_in` | Use `ai.interactive.resume_check_in`. |
| `ai.provider`, `ai.summary`, `ai.voice_update` | List the task under `tasks` of a provider in `ai.providers`. |
| `ai.model`, `ai.interactive.model` | Set `model` on a provider in `ai.providers`. |
| `ai.claude` | Delete it. Job reviews run 4 at a time; `ai.providers.<name>.max_parallel` can lower that. |
| `ai.ollama` | Set `model` and `tasks` on `ai.providers.ollama`. The built-in `ollama` provider uses `http://localhost:11434/v1`. |
| `plugins.job_search.enrichment.provider`, `.model`, `.fit_notes` | Set `plugins.job_search.provider` or `plugins.job_search.tasks.fit_notes` to a provider in `ai.providers`. |
| `tracker.warn_unknown_status` | Delete it. To stop the warning for a status of your own, list the status under `tracker.extra_statuses`. |
| `plugins.job_search.scraper.enabled` | Delete it. Searching is on again, even if this was `false`. `jobs run` searches the sites listed under `plugins.job_search.sources`, so remove a site there to skip it. |
| `plugins.job_search.scraper.parallel_workers` | Use `plugins.job_search.scraper.max_parallel`. |
| `plugins.job_search.scraper.max_pages` | Delete it. Set `plugins.job_search.scraper.max_results`, the most jobs per search. |
| `plugins.job_search.sources.linkedin.results_wanted_per_query`, `plugins.job_search.sources.indeed.results_wanted_per_query` | Delete it. Set `plugins.job_search.scraper.max_results`, the most jobs per search on LinkedIn, Indeed, and Apple. |
| `plugins.job_search.sources.linkedin.hours_old`, `plugins.job_search.sources.indeed.hours_old` | Delete it. Set `plugins.job_search.scraper.max_age_days`, the oldest job to keep on Hacker News jobs, LinkedIn, and Indeed. |
| `plugins.job_search.locations.home_city` | Move it up one level, to `plugins.job_search.home_city`. |
| `plugins.job_search.enrichment.enrich_fit`, `plugins.job_search.enrichment.enrich_notes` | Delete it. The job review is on again, even if this was `false`. Set `plugins.job_search.enrichment.enabled: false` to turn it off. |
| `plugins.job_search.enrichment.enrich_is_remote` | Delete it. Every job review labels the job remote, hybrid, or onsite. |
| `plugins.job_search.enrichment.force_recook_cooldown_hours` | Delete it. Set `plugins.job_search.enrichment.backfill_cooldown` to a duration such as `24h`, or to `0` or missing. |
| `plugins.job_search.persona` | Keep your job titles in `roles` and your background in `context.md`. |
| `scheduler.jobs` | Use `plugins.job_search.scheduler.run`. The run is on unless it sets `enabled: false`, so a `time: null` that kept it off now needs `enabled: false`. |
| `scheduler.discovery` | Use `plugins.job_search.scheduler.discovery`. The run is on unless it sets `enabled: false`, so a `time: null` that kept it off now needs `enabled: false`. |
| `daily_driver` | Delete it. Data files are always in the workspace folder. |

Run `daily-driver doctor` to see the warnings again.

## `jobs` is an invalid choice

Job search is opt-in. While it is off, and outside a workspace, `jobs` is not a command. To switch it on, add `plugins: {job_search: {}}` to `.dd-config.yaml`, or, if a `job_search` block already sets `enabled: false`, remove that line. Run `daily-driver doctor --fix` to add the job sections to the prompts and README. For a new workspace, use `daily-driver init --job-search`. `jobs run` with no site turned on under `sources` prints a warning and still reviews the jobs that wait for a review ([usage.md](usage.md#enable-it)).

## Agents still installed after you turn a run off

`scheduler status` marks them `yes, turned off`. They keep firing until you run `daily-driver scheduler install`, which removes them. This applies to a run with `enabled: false` and to the runs of a plugin that is off.

## `Job boards` (WARNING, not ERROR)

An enabled Greenhouse/Ashby/Lever source has no boards pinned in config and an empty (or never-run) `discover-boards` cache, so that platform has nothing to scrape. Run `daily-driver jobs discover-boards` to populate the cache, or pin boards directly under `*_boards` in config.

## `Jobs CSV columns` (OK, not WARNING)

`jobs.csv` carries one or more columns daily-driver's canonical header does not write. Headers are never migrated, so a hand-added column and a column left behind by a rename look identical — this reports informationally rather than as a WARNING, since a column you meant to keep must not raise a row you can never clear. Keep it if it's yours; otherwise delete the column by hand (no automatic migration exists).

## `jobs` fails on Apple (or another Playwright source)

The Apple careers scraper needs Playwright browsers. On macOS, `daily-driver doctor` flags the missing browser when a Playwright source is enabled. Lead with:

```bash
daily-driver doctor --fix
```

For a manual install, see [Playwright browser install](install.md#playwright-browser-install-optional).

Other sources keep working without Playwright. To restrict a run to non-Playwright sources while debugging:

```bash
daily-driver jobs run --sources remoteok,weworkremotely,hn_jobs,hn_who_is_hiring,greenhouse,ashby,lever,workable,workday,linkedin,indeed
```

## launchd plist won't load

`launchctl load` failures usually mean one of the following:

1. **XML malformed.** Run `plutil -lint ~/Library/LaunchAgents/com.daily-driver.<name>.plist`
2. **Label collision** with a previously-loaded plist. Run `launchctl list | grep daily-driver`, unload stragglers with `launchctl unload <path>`, then re-run `daily-driver scheduler install`.
3. **Path to `daily-driver` not absolute.** The scheduler resolves `daily-driver` via `shutil.which` at install time. If you moved your venv after installing, re-run `daily-driver scheduler install`.
4. **macOS blocked the job.** Check System Settings > Login Items and Extensions.

View scheduler logs (one pair per job: `checkin`, `day-start`, `day-end`, and, when job search is on, `jobs` and `jobs-discover`):

```bash
tail -f .daily-driver/state/logs/launchd-checkin.out
tail -f .daily-driver/state/logs/launchd-checkin.err
tail -f .daily-driver/state/logs/launchd-jobs.out
tail -f .daily-driver/state/logs/launchd-jobs.err
tail -f .daily-driver/state/logs/launchd-day-start.out
tail -f .daily-driver/state/logs/launchd-day-end.out
```

## Scheduled day-start / day-end didn't open a session

When launchd fires `day-start` or `day-end`, it cannot open a terminal itself — the launchd background context has no controlling terminal, and from it AppleScript cannot drive iTerm2 / Terminal.app (the Apple Events handshake hangs, notably while the screen is locked). Instead the firing posts a clickable desktop notification; clicking it opens the session in a new tab from your own session, where the one-time Automation permission is available.

- If clicking the notification does nothing, run `daily-driver day-start` (or `day-end`) manually.
- Clickable notifications need `terminal-notifier` (`brew install terminal-notifier`); without it the notification shows the command to run.
- The first click triggers macOS's one-time Automation prompt — grant it under **System Settings > Privacy & Security > Automation** (allow control of iTerm2 / Terminal).
- Check `launchd-day-start.err` / `launchd-day-end.err` if no notification appears at all.

## Calendar events are missing in VS Code

Daily Driver reads your calendar with icalBuddy. On recent versions of macOS, icalBuddy can fail when you run it in the built-in terminal of Visual Studio Code (VS Code). The cause is a macOS permission problem that involves VS Code. A tested fix is not available yet.

- Daily Driver skips your calendar events and prints a `WARNING` line that contains `calendar: icalBuddy exited` or `calendar: icalbuddy timed out`.
- Everything else works. Your list, planning, check-ins, and summaries do not need the calendar.
- To confirm the cause, run `icalBuddy calendars` in the Terminal app and in the VS Code terminal. If it lists your calendars in one and fails in the other, the terminal app is the cause.
- The usual setup step is to allow your terminal app under **System Settings > Privacy & Security > Calendars**. For VS Code, this step may not be enough.

## Tracker locks / "file in use"

A crash does not leave the tracker locked: the operating system releases the lock when the process exits. If a command waits on the tracker, another daily-driver process holds `.daily-driver/state/tracker.lock`. Find it and stop it:

```bash
lsof .daily-driver/state/tracker.lock
```

Do not delete `tracker.yaml`.

## Focus mode stuck on

```bash
daily-driver focus off
```

Or delete the lock manually:

```bash
rm .daily-driver/state/focus.lock
```

## `daily-driver` not on PATH after install

pipx puts the `daily-driver` command in `~/.local/bin`. Run `pipx ensurepath`, then open a new terminal window.

## pipx says `daily-driver` was already on your PATH

An older copy installed with `pip` is still there, and it can run instead of the pipx copy. `type -a daily-driver` lists both copies, and the first one is the copy that runs. To remove the older copy, follow [Upgrade from a pip install](install.md#upgrade-from-a-pip-install).

## Pydantic import error

```text
ModuleNotFoundError: No module named 'pydantic_core._pydantic_core'
```

A version mismatch between `pydantic` and `pydantic-core`. Fix it with:

```bash
pipx reinstall daily-driver
```

## An AI call fails or times out

A failed call prints the task and the provider, such as `summary via claude failed`, with the last lines of the program's error output.

| Message | Cause | Fix |
| --- | --- | --- |
| `summary via claude timed out after 900s` | The call ran past its time limit. | Run again with `--timeout SECONDS`, or set `timeout` on the provider in `ai.providers`. For job reviews, raise `plugins.job_search.enrichment.enrich_timeout`. |
| `<program> not found on PATH` | The program of the provider is not installed, or not on `PATH`. | Install it, or move the task to another provider. `daily-driver doctor` shows the `ai:<provider>` row. |
| `<program> is not executable` | The file has no execute permission, or it is a folder. | Run `chmod +x <program>`, or set the provider template to the correct program. |
| `<program> could not start` | The file is not a program that this system can run. The message gives the system error. | Install the program again, or set the provider template to the correct program. |
| `cannot use working directory <path>` | The workspace folder does not exist, is not a folder, or you cannot open it. | Check the `--workspace` path and its permissions. |
| `<provider> not reachable at <url>` | The model server is not running. | Start LM Studio or ollama. See [Local models](local-models.md#troubleshooting). |
| `<provider> serves <task> but has no model` | An HTTP provider needs a `model` once it runs a task. | Set `ai.providers.<provider>.model`. |
| `the last session was started with <provider>` | `resume` found a saved session from another provider. | Run `day-start`, or `check-in --no-resume`. |

For model server problems, see [Local models](local-models.md#troubleshooting).

## Resetting a workspace

To start clean without losing tracker data:

```bash
cd <workspace> && test -f .dd-config.yaml && rm -rf .claude/commands/daily-driver .claude/agents/daily-driver .opencode/commands/daily-driver .daily-driver && daily-driver init .
```

Replace `<workspace>` with the full path to your workspace. The line stops at the first step that fails, so it deletes nothing outside a workspace. `tracker.yaml` is not touched.

- Kept: your own commands and agents in `.claude/commands/user/`, `.claude/agents/user/`, and the top level of `.claude/commands/` and `.claude/agents/`.
- Lost:
  - every file in the deleted `daily-driver` folders, including your edits to shipped files and the files you added
  - your edits to `README.md`, because the manifest that detects edits is deleted
  - anything you added inside the `permissions`, `hooks`, and `metadata` blocks of `.claude/settings.local.json`, such as saved allow rules
- Cleared: the focus lock, the daily state, the `resume` session pointer, the scheduler logs, and the board discovery cache in `.daily-driver/`. If you use the scheduler, run `daily-driver scheduler install` afterwards.

If `init` fails, fix the error it names and run `daily-driver init .` again. To regenerate only the managed files, run `daily-driver doctor --reset`.
