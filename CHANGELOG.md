# Changelog

User-visible changes per release, newest first; each entry links its PR. Granular history lives in `git log`. Pre-1.0 sections were written as a rolling summary under a no-external-users assumption.

## [Unreleased]

### Added

- **`paths daily-notes --previous` prints the latest notes file before today, or before `--date`.** It prints nothing and exits 0 when there is none. (#300)
- **`plan_style` chooses how `day-start` plans your day.** `schedule`, the default, keeps the time-blocked plan. `priorities` gives an ordered table with a reason for each item, and only real appointments get a time. `check-in` follows the same style. Set it at the top level of `.dd-config.yaml`, then run `daily-driver doctor --fix`. See [`plan_style`](docs/configuration.md#plan_style). (#299)
- **`daily-driver gather sessions` lists your Claude Code and opencode sessions.** `day-start`, `day-end`, and `check-in` now use it instead of listing Claude Code transcript files, so opencode sessions show up too. (#293)
- **Daily Driver's commands now work in opencode.** opencode does not read `.claude/commands/`, so typing `/` in an opencode session showed no Daily Driver commands. `init` and `doctor --fix` now also write them to `.opencode/commands/daily-driver/`: type `/daily-driver/day-start`, `/daily-driver/check-in`, and so on. `day-start`, `day-end`, and `check-in` include the `work-planner` agent's instructions. If your workspace is a git repository, add `.opencode/commands/daily-driver/` to its `.gitignore`; new workspaces have it. (#292)
- **Python 3.13, 3.14, and 3.15 are supported.** Daily Driver is now tested on Python 3.11 through 3.15. `python-jobspy` 1.2.0 or later is required, because 1.1.82 cannot install on Python 3.13 or later. (#284)
- **`daily-driver config defaults` prints the settings file that `init` writes, with every default.** Compare your file with it to see what you changed. `--plugin job_search` includes the settings of a plugin. (#282)
- **`daily-driver start` and `daily-driver end` are aliases of `day-start` and `day-end`.** (#282)
- **Each scheduled run has an `enabled` setting.** `scheduler.checkin`, `plugins.job_search.scheduler.run`, and `plugins.job_search.scheduler.discovery` take `enabled: false`, which stops the run and keeps its settings. (#282)
- **`ai.providers.opencode.model` now sets the model of opencode sessions too.** The opencode session screen has no model option, so day-start, day-end, check-in, and resume used the model from opencode's own config. Before each opencode session, Daily Driver now sets `model` in `opencode.json` in the workspace and changes nothing else in that file: the other settings, layout, and permissions stay. A `--model` option wins. With no model set, the file is not touched. A provider of your own can do the same for another program with the new `model_file` setting. See [Sessions](docs/providers.md#sessions). (#281)

### Changed

- **`day-end` no longer offers to plan tomorrow.** `day-start` builds the plan the next morning, from the `carry_forward` list in the notes and fresh calendar and tracker data. (#299)
- **`day-start`, `day-end`, and `check-in` give Claude Code and opencode the same steps and the same `work-planner` instructions.** The command files now hold the `work-planner` agent's instructions in Claude Code too, so a command that you type in a session you started yourself gets them. Run `daily-driver doctor --fix` to update a workspace. (#294)
  - At the end of `day-end`, the AI saves the patterns it noticed with its memory tool, if it has one. Before, only Claude Code saved them, in its memory folder.
  - Before it uses the current date or time, the AI runs `date`.
  - When `daily-driver day-start` has not run today, `check-in` now names that command in Claude Code too, not `/daily-driver:day-start`. Only `daily-driver day-start` records the start of your day.
  - A new `voice-profile.md` tells you to run `daily-driver voice-update --from <file>`, not `/daily-driver:voice-update`.
- **BREAKING: the `--agent` option of `day-start`, `day-end`, `check-in`, and `resume` is removed, and so is the `{agent}` placeholder of provider templates.** The commands carry the `work-planner` instructions, so no agent is loaded. A provider of your own whose template uses `{agent}` fails to load; remove that group from the template. (#294)
- **BREAKING: the Claude Code hook that added the current time to each message is removed.** The `work-planner` instructions tell the AI to run `date` instead, in every harness. `doctor --fix` removes the hook from `.claude/settings.local.json`. Daily Driver no longer manages `.claude/hooks/`; you can delete `.claude/hooks/hook-current-time.sh`. (#294)
- **BREAKING: several job search settings are renamed, merged, or removed.** A settings file that still has an old setting shows a warning that names the new one, and the old setting is ignored. If you had turned searching or the job review off with one of them, it is on again, and so is a scheduled run you had turned off (#282, #283):

  | Old | New |
  | --- | --- |
  | `locations.home_city` | `home_city`, one level up |
  | `scraper.enabled` | none: `jobs run` searches the sites under `sources` |
  | `scraper.parallel_workers` | `scraper.max_parallel`, default 4 (was 8) |
  | `scraper.max_pages`, `sources.linkedin.results_wanted_per_query`, `sources.indeed.results_wanted_per_query` | `scraper.max_results`, the most jobs per search on LinkedIn, Indeed, and Apple |
  | `sources.linkedin.hours_old`, `sources.indeed.hours_old` | `scraper.max_age_days` |
  | `enrichment.enrich_fit`, `enrichment.enrich_notes` | `enrichment.enabled`, which turns the whole job review on or off |
  | `enrichment.enrich_is_remote` | none: every review labels the job remote, hybrid, or onsite |
  | `enrichment.force_recook_cooldown_hours` | `enrichment.backfill_cooldown`, a duration such as `24h` or `30m`, or `0` or `missing` |

- **BREAKING: `jobs backfill --cooldown-hours N` is now `--cooldown DURATION`,** such as `--cooldown 12h`. `0` and `missing` work as before. (#283)
- **Playwright is pinned to one version (1.65.2).** Each Playwright version needs its own browser download, so a reinstall no longer brings a new one. After an upgrade that changes the pin, run `daily-driver doctor --fix` once. When the browser build is missing but another build is in the cache, the `doctor` warning names both builds. (#290)
- **`scraper.search_terms` adds to the search words that come from `roles`.** Before, it replaced them. An empty `search_terms:` with no list is now an error; write `search_terms: []` or delete the line. (#283)
- **`scraper.max_age_days` now applies to LinkedIn and Indeed as well as Hacker News jobs, and its default is 7 days.** Before, LinkedIn and Indeed used their own `hours_old` (7 days), and Hacker News jobs used 30 days. (#283)
- **Job reviews no longer assume that you live in Vancouver, BC.** With no `home_city`, the review prompt names no city. Before, the AI was told that every workspace without one was based in Vancouver. (#283)
- **Job reviews run 4 at a time on every provider.** `ai.providers.<name>.max_parallel` now has no default and can only lower that number, for a model server that answers fewer requests at once. (#283)
- **`jobs run` with no site under `sources` says so.** It still reviews the jobs that are waiting for a review. (#283)
- **BREAKING: `tracker.warn_unknown_status` is removed.** To stop the warning for a status of your own, list it under `tracker.extra_statuses`. (#283)
- **`focus on --for` also accepts days, such as `1d`, and upper-case units, such as `2H`.** (#283)
- **The settings file that `init` writes is shorter.** It routes the job review with `tasks: {fit_notes: claude}` and leaves out the `claude` command templates, `plugins.job_search.provider`, the `discovery` settings, `scraper.user_agent`, and `scraper.browser`. Their defaults apply, and the docs describe them. (#283)

- **The settings file that `init` writes shows each setting with its default value.** Change a value to change it. Settings that cannot be shown as a default, such as the shipped `claude` commands, job search `locations`, and job sites, are samples that start with `# `. The settings docs are now [Settings](docs/configuration.md), [Providers](docs/providers.md), and [Job search](docs/job-search.md), and each settings table shows its defaults. Existing workspaces keep their settings file. (#282)

- **BREAKING: the `daily_driver.output_dir` setting is removed.** The tracker, daily plans and notes, and job search files are always in the workspace folder. A `daily_driver` section now shows a warning and is ignored, unless `output_dir` is another folder. That case stops with a message: move the files from that folder into the workspace folder, then delete the section. `daily-driver paths output` and the `output_dir` key of `paths --json` are removed too; use `paths root`. (#282)
- **BREAKING: `scheduler.jobs` and `scheduler.discovery` move to `plugins.job_search.scheduler.run` and `plugins.job_search.scheduler.discovery`.** All job search settings are now in one section. The old settings show a warning and are ignored, so the runs use their defaults until you move your times. A run that `time: null` kept off is now on: set its `enabled: false` to keep it off. The `jobs run` and `jobs discover-boards` commands do not change. (#282)
- **A setting that Daily Driver does not recognize now shows a warning and is ignored.** This covers spelling mistakes and removed settings, which used to stop every command. `doctor` fails until the setting is gone. A value of the wrong type still stops every command. (#282)
- **A full `scheduler install` removes the background job of every run that is turned off.** Before, it removed only the jobs of a plugin that was off. `scheduler status` shows such a job as `yes, turned off`. (#282)
- **`--help` and `help commands` list commands in alphabetical order.** (#282)
- **With job search off, Daily Driver acts as if job search did not exist.** `--help` and `help commands` do not list `jobs`, and `jobs` gets the error for an unknown command (exit 2) instead of a message about job search. `help` shows no job statuses, `sources` topic, or `jobs prune` date flag, `scheduler install jobs` gives the unknown-job error, `scheduler uninstall` accepts `jobs` only while its agent is still installed, and the `init` summary mentions job search only when it is on, or when `init --force` switched it off. Outside a workspace, job search counts as off. (#282)
- **`config defaults` and `help` stop with an error when `--workspace PATH` is not a workspace.** Before, they showed the values for no workspace. (#282)
- **A spelling mistake inside a job search source, such as `sources.linkedin.enabld`, now shows a warning and is ignored.** Before, it stopped every command and named the wrong setting. (#282)
- **A `.dd-config.yaml` that is not valid YAML, or cannot be read, gives an error that names the file and, for YAML, the line.** `help` and `config defaults` show a warning and the values for no workspace instead. (#282)
- **A schedule time must be written as `HH:MM`.** A number such as `9`, or `true`, now stops every command with an error. Before, `day_start: 9` meant 00:09. (#282)
- **BREAKING: the `plugins.job_search.persona` setting is removed.** Job reviews read the job titles in `roles` and your `context.md` instead. Before, a workspace with no `persona` got reviews for a site reliability, platform, or infrastructure engineer. A settings file that still has `persona` shows a warning, and the setting is ignored. (#282)

- **BREAKING: AI is now provider-agnostic. You choose a provider for each task under `ai.providers`.** Daily Driver has four built-in providers: `claude` and `opencode` (programs), and `lmstudio` and `ollama` (model servers that speak the OpenAI-compatible API). A provider lists the core tasks it runs under `tasks` (`interactive`, `summary`, `voice_update`). A task that no provider lists runs on `claude`, so a workspace with no `ai:` block works as before. For example, `ai: {providers: {opencode: {tasks: [interactive, summary]}}}` runs day-start, day-end, check-in, resume, and summary on opencode. Job search routes its own task with `plugins.job_search.provider` and `plugins.job_search.tasks.fit_notes`. You can add a provider, or change a built-in one, in `.dd-config.yaml` with command templates, `parent_provider`, `model`, `timeout`, and `max_parallel`. See [Settings](docs/configuration.md#ai) and [Local models](docs/local-models.md). (#280)

  - `--model` on `day-start`, `day-end`, `check-in`, `resume`, `summary`, and `voice-update` takes any model name. It was limited to `sonnet`, `opus`, and `haiku`.
  - `summary` is an agent task. Daily Driver lists the daily plans, daily notes, and tracker file for the range in the prompt, and the provider reads them. With no such files in the range, `summary` prints a note and makes no AI call. `summary` no longer takes `--agent` or `--session-name`, and `voice-update` no longer takes `--session-name`. Neither runs with the `work-planner` agent now.
  - `--timeout` on `summary` and `voice-update` defaults to the `timeout` of the provider, then 900 seconds for `summary` and 180 seconds for `voice-update`. The default was 180 seconds for both.
  - `summary` and `voice-update` show a status line with the provider and the seconds elapsed on stderr while they wait.
  - `resume` and a continuing `check-in` use the provider's `resume` template, and refuse a session that another provider started.
  - For a provider without Claude Code's `.claude/` files, such as opencode, the launcher's instructions are written to `.daily-driver/state/prompts/<command>.md` before each launch.
  - `doctor` shows one `ai:<provider>` row for each provider in use, with the tasks it runs. It warns about a provider you defined that runs no task. The `cli:claude`, `AI providers`, `Enrichment provider`, and `Ollama NUM_PARALLEL` rows are gone.
  - ollama is reached through its OpenAI-compatible `/v1` address. Set its context window on the ollama server, and there is no `num_ctx` sizing from Daily Driver.
  - `docs/ollama-setup.md` is now `docs/local-models.md` and covers LM Studio and ollama.

  A command warns about a removed setting in the config, names the replacement, and ignores the setting:

  | Removed | Use instead |
  | --- | --- |
  | `claude.resume_check_in` | `ai.interactive.resume_check_in` |
  | `ai.provider`, `ai.summary`, `ai.voice_update` | `tasks` on a provider under `ai.providers` |
  | `ai.model`, `ai.interactive.model` | `model` on a provider under `ai.providers` |
  | `ai.claude.max_parallel` | `ai.providers.claude.max_parallel` |
  | `ai.ollama` (`endpoint`, `timeout`, `max_parallel`) | `ai.providers.ollama` with `model`, `tasks`, `timeout`, `max_parallel`; the built-in address is `http://localhost:11434/v1` |
  | `plugins.job_search.enrichment.provider`, `.model`, `.fit_notes` | `plugins.job_search.provider`, or `plugins.job_search.tasks.fit_notes`, naming a provider |

  ```yaml
  # Before (rejected):
  ai:
    summary:
      provider: ollama
      model: qwen2.5:14b
  plugins:
    job_search:
      enrichment:
        provider: ollama
        model: qwen2.5:14b

  # After:
  ai:
    providers:
      ollama:
        model: qwen2.5:14b
        tasks: [voice_update]
  plugins:
    job_search:
      provider: ollama
  ```

  The old `summary` route to ollama gave the model no data. `summary` now needs a program that reads files, so move `summary` to `claude` or `opencode`, and keep `ollama` for `voice_update` and job reviews.

### Fixed

- **A `jobs.csv` saved in an encoding other than UTF-8 now gives a clear error.** In `jobs run`, `backfill`, `verify`, `prune`, `promote`, and `doctor`, the message names the file and says to save it as UTF-8. A save in that encoding while `jobs run` is working counts as a failed save. (#300)
- **A `jobs.csv` saved with another separator during `jobs run` is no longer overwritten.** The save fails and says to save the file as comma-separated. (#300)
- **A failed backup is tried again before `jobs backfill` next writes `jobs.csv`.** Before, the next write went ahead with no backup. (#300)
- **`claude` text tasks now have no tools.** Job reviews send Claude job descriptions from public sites, and `voice-update` sends your writing samples. Before, that call could still use tools, including any your permission settings allow without asking. An entry that sets its own `claude` `text` template must add `--tools ""` and `--strict-mcp-config` itself. (#300)
- **`gather git` no longer fails on a repository with no commits or a broken `.git` file.** A repository with no commits now has no commits to show. A repository under `gather.git.search_paths` that git cannot read, such as the leftover folder of a removed worktree, shows a warning with git's message, and the other repositories are still read. Before, either one stopped `gather git`, so day-start, day-end, and check-in had no commits. This also works when your system language is not English. A `--repo` that git cannot read still stops `gather git`, now with git's message. (#291)
- **Ctrl-C during job reviews can no longer freeze `jobs run` on Python 3.11 and 3.12.** When the interrupt arrived while the program was writing a log message, the parallel job reviews stopped forever and the run never ended. Ctrl-C now stops the reviews, keeps the finished results, and exits. (#284)
- **A scheduled `jobs run` stopped during job reviews can no longer freeze on Python 3.11 and 3.12.** launchd stops a run with SIGTERM, which had the same problem as Ctrl-C. SIGTERM now stops the reviews the same way, keeps the finished results, and exits with code 143. (#285)
- **Edits you make to `jobs.csv` while `jobs run` or `jobs backfill` is working are no longer overwritten.** A save now changes only the cells the program has a new value for, and a cell you edited keeps your text. This covers rows the run just added, your own columns, and notes or statuses set before a closed posting is marked. A row you delete stays deleted. `jobs backfill` also stops reformatting cells it did not change, such as a `7/10` Fit or a blank date. A posting that a run marks closed is no longer scored in the same run. A `jobs.csv` or archive saved without a final newline no longer has the next added row joined onto its last row. (#300)
- **A date in another format or a short row in `jobs.csv` no longer stops `jobs backfill` or `jobs run`.** The cell is read as empty, a warning names the row and column, and your text stays in the file. Write dates as `YYYY-MM-DD`. (#300)
- **`init` no longer replaces a `README.md` that it did not write.** The file is kept, and `init` and `doctor --fix` say so. This also keeps your edited `README.md` when `.daily-driver/manifest.json` is missing, for example after a clone. `init --force` and `doctor --reset` still overwrite it. (#300)
- **`day-start` now carries work forward from your latest notes, not only yesterday's.** After a weekend or a break, it reads the last notes file you have, tells you its date, and checks the items against your list. If you edited `day-start.md`, `doctor --fix` keeps your version with the old step. (#300)
- **opencode text tasks (`voice-update` and job reviews) can no longer use tools, and opencode now runs in the intended folder.** The tool denial needs opencode 2. Before, `opencode run` worked in whatever folder you started `daily-driver` from, with that folder's opencode settings, for text and agent tasks. If you set your own `text` template for opencode, add `--agent daily-driver-text` to it. (#300)

## [1.4.1] — 2026-10-21

### Changed

- **Daily Driver installs with your default Python.** The install steps, `make install`, and the repair hints from `doctor` and job search no longer force Python 3.12. Any Python 3.11 or newer works, and the install stops with an error on an older one. `make install` now needs pipx and says how to install it when it is missing, instead of falling back to a `pip install --user` that fails on a stock Mac. The README now mentions `make install` for a copy of the code and points developers to `make setup-dev` and `make test`. The install steps now start with installing Homebrew and explain where pipx puts the `daily-driver` command. The README and install guide now show how to upgrade and uninstall, and how to replace a copy installed with `pip` by Daily Driver 1.3.0 or older. Troubleshooting covers the pipx warning that `daily-driver` is already on your PATH. (#276)

## [1.4.0] — 2026-10-20

### Changed

- **Install and repair hints recommend pipx.** When `doctor` finds a missing package, or job search finds its job board library or Playwright missing, the message now says to reinstall Daily Driver with `pipx reinstall --python python3.12 daily-driver`. Browser hints now name the Python that Daily Driver runs on (`<python> -m playwright install <browser>`) instead of a bare `playwright install`, which can install the browser for a different Python. `make install` from a source checkout now uses pipx when it is installed and falls back to `pip install --user`. (#275)

- **Job search is now opt-in.** A new workspace starts without it: no job settings in `.dd-config.yaml`, no job sections in the Claude prompts, README or `context.md`, no job rows in `doctor`, no `jobs` or `jobs-discover` launchd agents, and every `jobs` command exits 1 with a message saying how to switch it on. `daily-driver init --job-search` creates a workspace with job search on. An existing workspace with a `plugins.job_search` block keeps job search on with no edit, even if every option in the block is commented out. The new `plugins.job_search.enabled: false` switches it off and keeps the settings. The `init` summary now ends with `Job search: on` or `off`. Switching job search on or off shows in `doctor` as drift that names the change, and `doctor --fix` applies it. Re-run `scheduler install` to add or remove the jobs agents: it lists the agents it removed, and `scheduler status` flags any still installed while job search is off. (#266)

- **The config file `init` writes is shorter and plainer.** Comments are cut to one line per setting where possible, and settings that only matter to job search are left out unless you pass `--job-search`. A plain config drops from about 400 lines to 120. (#266)

- **The comments in a new `.dd-config.yaml` are written for people, not developers.** Each setting has one plain-language line that says what it does and which command uses it. The header explains how to turn a setting on and to run `doctor` after editing. Examples now show values you would use: turning on `calendar` turns on sync, and turning on `claude` makes check-in resume your last session. The `scheduler` section now says that `scheduler install` sets up check-in reminders at 11:00 and 15:00 even while the section is off. Existing workspaces keep their config; run `daily-driver init` in an empty folder to see the new file. (#269)

- **The Claude prompts track any kind of task, not only job applications.** The "Application Pipeline" steps in day-start, check-in and day-end are now "Review Tracker", and examples use general tasks. The job wording returns when job search is on. (#266)

- **Daily Driver is now licensed under the Apache License 2.0.** The package metadata declared MIT with no license file behind it, so neither the repository nor a built sdist carried the text it claimed. The full text is now at `LICENSE` and ships in both the wheel and the sdist. Apache 2.0 adds an explicit patent grant and a requirement to state changes, neither of which MIT provides. (#265)

### Removed

- **The `user_profile` and `recurring_tasks` config settings are gone.** Nothing read them: day-start takes your background and recurring tasks from `context.md`. A config that still has either block stops every command except `help` with a message that names the block, says where its content goes now, and lists any other problem in the file: delete the setting and the indented lines under it, and move anything you need into `context.md`. New workspaces get an empty `## Recurring Tasks` section in `context.md`. `help cadences` is gone with them. (#269, #271)

- **The `/daily-driver:daily-learning` command is gone,** along with day-start's optional interview-practice step. Your next `doctor --fix` removes the command from the workspace; your notes under `daily-learning/` are left alone. (#266)

### Fixed

- **A new install works with job search again.** python-jobspy 1.4.0 removed the salary helper and the country data that job search uses. On any install made after its release, reading pay from a description raised an error and location filtering recognized no country. Daily Driver now requires a python-jobspy older than 1.4. To repair an existing install, upgrade Daily Driver to this release. To stay on an older version, run `pipx runpip daily-driver install 'python-jobspy<1.4'`, or `pip install 'python-jobspy<1.4'` in the environment if you installed with pip. (#274)

- **A `scheduler` part you set only partly keeps the default for the rest.** `checkin: {days: weekdays}` used to install no check-in reminders, `jobs: {days: [mon]}` dropped the jobs run, and `discovery: {time: "02:00"}` ran every day instead of Saturday and Tuesday. Each line you leave out now keeps its default, and an empty part such as `jobs: {}` keeps all of them. To stop a run, use `time: null`, or `times: []` for check-in. Re-run `scheduler install` to rewrite the reminders. (#272)

- **day-start, day-end and `voice-update` now find `context.md` and `voice-profile.md` when `output_dir` is not `.`.** `init` writes both files to the workspace folder, where `status` checks them, but day-start, day-end and the work-planner agent read them from the output folder, and `voice-update` wrote the profile there. So planning ran without your background or recurring tasks, and the profile `init` made was never used. All of them now use the workspace folder. Run `doctor --fix` to update the day-start and day-end commands and the work-planner agent in an existing workspace. If you set `output_dir` and ran `voice-update`, move anything you want from `<output_dir>/voice-profile.md` into `voice-profile.md` in the workspace folder. (#269)

- **`doctor` no longer reports a removed managed file as missing forever.** When an upgrade stopped shipping a command, its entry stayed in the workspace manifest, and `doctor` warned about it with no way for `--fix` to clear it. (#266)

### Documentation

- **The README and the user and developer guides match the commands and settings, in plain language.** The README, install, quick start, usage, settings, concepts, and local AI guides are rewritten for people who are not developers. Troubleshooting now covers calendar events that are missing in the Visual Studio Code (VS Code) terminal. The install steps now use pipx with Python 3.12, because the Python from Homebrew refuses a plain `pip install`. The calendar warning now points to the calendar steps in `docs/install.md`. Corrected wrong statements, among them: `check-in` starts a fresh session unless `claude.resume_check_in` is true, repeating `voice-update --from` keeps only the last one, the scheduler has no `day-cycle` job, and the troubleshooting reset recipe no longer deletes your own `.claude/` commands. The guides also cover this release: after `init --job-search`, `jobs run` needs `scraper.enabled: true` and a source; the removed `user_profile` and `recurring_tasks` settings stop every command except `help`; and recurring tasks go under `## Recurring Tasks` in `context.md`. What `doctor --fix`, `doctor --reset` and `init --force` keep and delete is in one table in `docs/configuration.md`, including that they drop the allow rules Claude Code saved in `.claude/settings.local.json` when they regenerate the managed files. (#270)

## [1.3.0] — 2026-09-09

### Added

- **A job board that lists nothing is now re-probed six times less often, and the sweep says how many there are.** Every sweep re-probed boards on one flat `discovery.reprobe_days` cadence, so a board that had moved to another applicant tracking system and returned an empty listing forever cost the same budget as a board actively posting — and in a live workspace 8,054 of 9,666 swept slugs recorded zero role matches with no way to tell the two apart. A board answering with zero postings for `discovery.dormant_after_empty_sweeps` probes in a row (default 2) is now dormant: its cadence stretches by `discovery.dormant_reprobe_multiplier` (default 6, so 30 days becomes 180) and the freed slots go to boards that actually post. This is deliberately narrower than "no matching roles" — a board listing jobs you don't match is alive and keeps its normal cadence, which is the case the new `total` count exists to distinguish. Dormancy defers a re-probe, it never cancels one: a single non-empty probe resets the streak, `--full` re-probes every dormant board, a pinned board is scraped whatever discovery concluded, and nothing is ever written to the permanent dead cache. Re-probes are now ordered by how overdue each board is against its own cadence rather than by raw timestamp, so dormant boards cannot monopolise `max_reprobe_per_sweep` and starve the ones that post. The sweep summary reports empty and dormant counts, and `-v` now distinguishes an empty board from one whose postings simply don't match. Set `dormant_after_empty_sweeps: 0` to disable. Boards swept before the previous release carry no posting count and are never treated as empty; they pick one up on their next re-probe. (#253)

- **`doctor` now names any `jobs.csv` column daily-driver does not write.** Headers are never migrated, so an unrecognized column is carried through every rewrite verbatim — that is what keeps a column you added by hand alive, and it equally preserves one left behind by an old rename. The check names which columns those are and reports OK rather than a warning, because nothing can tell a column you meant to keep from one an old rename stranded — so a stale leftover stops being invisible without nagging you about a deliberate addition. It repairs nothing; removing a column stays a by-hand edit. (#249)

### Changed

- **`jobs discover-boards` now prints a table instead of a paragraph per platform.** Each sweep emitted a single run-on sentence per platform — upwards of 220 characters of nested parentheticals — followed by a fixed block of explanatory prose, every run. The same numbers are now one row per platform (`Probed`, `Matched`, `New`, `Empty`, `Dormant`, `Dead`, `Failed`), with a dash for zero so the real counts stand out, and the totals on one line beneath. Only conditions worth acting on are called out: probes that failed and need a re-run, or a platform swept against a cached slug list because the upstream fetch was unreachable — the latter was previously buried mid-sentence as `(cached slug list)`. A clean sweep now prints the table and a single totals line and stops. The standing paragraph explaining what matched boards are for and where the re-probe knobs live is gone: it moved to `docs/commands.md`, and the generated `.dd-config.yaml` it would have pointed at already carries every knob's description. The table itself is untitled, because the progress block already names the sweep on stderr — printing it again over the table repeated it, and stdout now carries the data alone so a redirect captures no heading. The group progress bar now ends at `N/N` rather than being left at `0/N`: no platform was ever marked finished, because the sweep reports per-slug progress and has no per-platform completion hook. It still jumps to its final count when the sweep returns rather than advancing platform by platform. The note about failed probes also no longer says a re-run needs the same flags: a probe that fails transiently records nothing, so a slug never probed before stays absent from the cache, and one that failed its re-probe keeps the entry and stamp it already had — still overdue, and ranked ahead of every board swept since. A plain sweep picks up either, so attaching a `--full` caveat to a failure was misleading. The summary now goes to stdout, matching `jobs status`, so a scheduled sweep's results land in `launchd-jobs-discover.out` rather than `.err`; errors still go to stderr. `--json` is unchanged and still carries every field, including the per-platform `restaled` and skip counts the table omits. (#253)

- **`jobs prune --min-fit N` archives untriaged rows the fit scorer already judged poor.** Prune could only select rows by Status and age, and its default targets (`dropped`, `rejected`, `closed`) never reach the bulk of a real file — in a live workspace 4,801 of 4,872 rows were untriaged, over half of them scoring Fit 1-4, and `jobs prune --older-than month` reported "No rows match prune criteria". `--min-fit` adds a second selection channel: rows with `found` or blank Status scoring below N are archived alongside the usual status targets. A row you have acted on is never archived by fit whatever it scored, an unscored row is left alone (absence of a score is not a low score), and `--older-than` still gates both channels, so a low-fit row confirmed live recently stays. Archiving runs through the normal path, so orphaned cached descriptions are cleaned up — the hand-written scripts this replaces bypassed that. (#218)

- **Board discovery can now run on a schedule, and `jobs run` reports how much of the board universe it has never looked at.** Only `jobs discover-boards` populated the matched-board cache and nothing called it automatically, so an interrupted sweep left a shrunken board list that every later run scraped silently — in a live workspace the sweep had last run a month earlier and 428 Ashby slugs had still never been probed. `scheduler install` now installs a `jobs-discover` agent on its own `scheduler.discovery` cadence (default 23:59 Saturday and Tuesday), separate from the scrape so a hung sweep cannot block it. Both `jobs run` and `jobs status` now report per-platform coverage — how many boards are being scraped and how many slugs have never been probed — so a partial sweep is visible instead of silent. Re-run `scheduler install` to pick up the new agent. (#221)

- **`jobs prune` now targets `skipped` rows by default, and `--older-than` defaults to `14d`.** `skipped` is not a scraper verdict — nothing in the pipeline ever writes it, so it is purely your own triage, and every other pass already treats it as settled. It was nonetheless absent from the default target set, which left it unreachable: in a live workspace 1,992 of 3,163 rows carried it and no default invocation could ever archive one. `--older-than` also moves from `1d` to `14d`, a fortnight being a more honest default for "I am done with this" than a single day. Both changes mean a bare `jobs prune` selects considerably more than it used to on an established workspace — preview with `--dry-run` before the first run. (#248)

- **Docs and examples no longer name real companies.** Board slugs, dedup examples, sample job titles and test fixtures now use placeholder names (`company-a`, `Foo Systems Inc.`, `Company H`) instead of real employers. Example slugs in the config docs are deliberately fake; replace them with the boards you want to scrape. (#244)

- **The Greenhouse source no longer ships a pre-pinned board.** `plugins.job_search.sources.greenhouse.greenhouse_boards` now defaults to `[]`, matching Ashby and Lever: the boards a run scrapes come from `jobs discover-boards`, and the pin list is for boards you always want regardless of role matches. The old `[anthropic]` seed dated from before discovery existed. Because a fresh workspace now scrapes no Greenhouse boards until the first sweep, `jobs run` warns when an enabled board source resolves to zero boards, and `doctor` reports the same with the command to run. (#243)

### Removed

- **Dropped the last references to the pre-0.4 `Date Last Seen` column.** `Date Verified` replaced it before 0.4 and no code has read, written, or renamed the old cell since, but a source comment still claimed the column was "renamed in place on first write" — contradicting the comment four lines below it, and the actual behaviour. That comment, its companion, and the migration paragraph under `jobs prune` in the command docs are gone. Nothing changes at runtime; there was no migration code to delete. (#249)

- **Dropped the pre-0.2.0 legacy jobs-lock cleanup.** The lock sentinel moved out of the output dir into the workspace state dir in 0.2.0, and every `jobs run` / `backfill` / `prune` / `verify` since has opportunistically unlinked any `.jobs.lock` left beside `jobs.csv`. Four releases on, the migration is done, so the helper and its four call sites are gone. (#246)

### Fixed

- **A `jobs run --no-enrich` that could not write to disk now says so and exits non-zero instead of reporting a clean run.** A `--no-enrich` run makes exactly one rewrite: the re-sighting flush that refreshes `Date Verified`, heals a missing description, and writes every description captured during the scrape to the sidecar. That flush caught its own `OSError` and did nothing but log it, and the exit gate that turns a degraded run into exit 1 explicitly excluded `--no-enrich` runs — so a run whose only write failed still printed `Scraper complete: N new jobs appended to jobs.csv. (enrichment skipped)` and returned 0. Because the message went through the logger rather than the console, nothing was visible at the default log level either: on the nightly scheduled run, which is the run that uses the flag, a full disk or a permissions change looked identical to a healthy scrape. Injecting an `OSError("disk full")` into the sink's write confirmed exit 0 with the re-sighting silently lost. The failed flush now sets the same sticky `persistence_degraded` flag that a failed periodic save sets — one flag, one meaning of "this run did not persist cleanly" — prints a console warning naming the file and the error, and the exit gate no longer makes an exception for `--no-enrich`. The `N new jobs appended` count in the summary is unaffected and stays ungated: those rows are appended per source during the scrape and are already on disk before this flush runs. The enriching path is unchanged — its final flush still raises loudly rather than being swallowed. (#260)

- **Workers throttled at the same moment no longer retry in lockstep.** The retry schedule was a pure function of the attempt number, so every worker rate-limited in the same instant computed the same wait, slept it, and re-fired as one burst -- the shape a rate limiter exists to reject. A verbose sweep caught three Ashby boards stepping through 3s, 6s and 12s on identical timestamps before all three gave up. Each wait is now spread randomly over up to double its length, which only ever adds: the exponential floor still holds and a `Retry-After` is never shortened. Near the 30s cap the spread narrows to the headroom left rather than being clipped against it -- clipping would land every draw past that headroom on exactly 30s, which for a 20s wait is half of them, recreating the same shared value. A wait at or beyond the cap keeps its own value, since it cannot spread upward without passing the cap and clamping it down would retry before the server allowed. This sits in the shared HTTP retry path, so every board source and the enrichment fetcher get it, not just discovery -- the wide greenhouse and lever worker pools convoy the same way whenever a server sends no `Retry-After`, they simply hit rate limits less often. Discovery's existing per-probe pacing is unchanged; it spreads the first request for each slug and never applied to retries. (#258)

- **A rate-limited job board is now actually waited out instead of being hammered and given up on.** Retries used a `Retry-After` header verbatim whenever the server sent one, and fell back to exponential backoff only when it was absent or unparseable. Ashby's limiter answers `Retry-After: 0`, which is a valid number, so the fallback never ran: all four attempts fired inside the same millisecond against a server actively throttling us, and the retry budget became a single try wearing the costume of four. A live sweep logged four attempts on one timestamp per board and failed 1,925 of 2,470 Ashby boards, leaving the platform 22% swept. The header is a lower bound — the earliest a retry is allowed, never the latest — so the exponential schedule now floors it: a `Retry-After` longer than the backoff is still honored, a shorter one no longer shortens the wait. This is the behaviour `docs/commands.md` already described ("up to 30s backoff per retry"). A fully throttled board now costs 10.5s of backoff (1.5s, 3s, 6s) where it previously cost none, so at Ashby's five-worker cap a sweep with that many failures takes roughly an hour longer and comes back with far more boards -- the ones it now waits for are ones it used to discard. Nothing bounds a sweep's runtime (the discovery lock's timeout governs acquiring it, not holding it, and the launchd jobs carry no timeout), and discovery runs on its own schedule hours clear of the daily scrape, so a longer sweep has nothing to collide with. (#255)

- **A missing `jobs.csv` is now an error instead of a clean empty result.** `jobs prune` reported "No rows match prune criteria", `jobs status` showed an empty status table, and `jobs verify` said "No rows due for verification" — all exiting 0 — whether the file held nothing or was not there at all. A workspace whose `jobs.csv` had been renamed therefore looked healthy from every one of those commands, and the only symptom was that nothing ever happened. All three now fail with `Error: jobs.csv not found at <path>` and exit 1, matching what `jobs backfill` and `jobs promote` already did. A file that exists and carries no rows is still a normal empty result, and `jobs run` still creates `jobs.csv` on a first run. `jobs status` stays quiet on a workspace that has never scraped, where having no `jobs.csv` is expected — it is run history plus a missing file that signals a lost one. (#247)
- **A job you have already rejected no longer stays in `jobs.csv` for as long as its posting stays live.** `jobs prune` aged every row on `Date Verified`, but each run re-stamps that column to today for any row it re-sights, whatever the row's status. The result was inverted: the more current a listing you had triaged away, the longer it clogged the file, and it could never mature past any `--older-than` cutoff. In a live workspace 1,188 of 1,992 `skipped` rows carried a `Date Verified` of that same morning. The status channel now ages on `Date Found` — how long the decided row has sat in the file — which is what the code already assumed, since `Date Verified` is seeded from `Date Found` on insert precisely "so prune ages from first-discovery". `--min-fit` is unchanged and still ages on `Date Verified`: for a row nobody has reviewed, whether the posting is still live is exactly the question. A row with no `Date Found` is kept rather than falling back to the re-stamped column. This is the same symptom `--min-fit` was added to work around in #218. The candidate table now shows both `Date Found` and `Date Verified`, because showing only the latter made a row selected on an eight-month-old `Date Found` display today's date — hiding the very reason it was listed, in the column you would check to sanity-check a dry run. (#248)
- **The Playwright browser warning now names the Python it checked, and its manual fix command targets that Python.** Playwright pins a browser build revision per release, so two interpreters on different playwright versions want different builds out of the same shared cache. The warning said only "Firefox browser not installed", which reads as plainly wrong to anyone who has installed Firefox — for their other Python. Worse, the alternate command it offered, `playwright install firefox`, resolves through PATH and can install the wrong revision into the wrong environment, leaving the warning exactly where it was. Both strings now carry the interpreter that was actually probed. `doctor --fix` was always correct and is unchanged.

  The check also no longer conflates two different failures. Probing returned a bare "not installed" whether the browser build was genuinely absent, playwright could not be run at all, or the dry-run failed outright — and the stderr explaining which was captured and discarded. A broken playwright was therefore reported as a missing browser, and `--fix` would dutifully try to download one, which cannot repair it. The two now read differently: a missing build keeps the download hint and the `--fix` hook, while a playwright that could not answer says so, quotes what it said, offers a reinstall command, and deliberately exposes no `--fix` hook. (#250)

- **A job board that dies after being matched now leaves the scrape list on its own.** An incremental `jobs discover-boards` sweep only probed slugs it had never seen, so a board that started returning 404 after discovery matched it kept its matched status forever and was re-fetched on every `jobs run` — the only way out was a full re-sweep or a hand-written `exclude_boards` entry. Sweeps now also re-probe boards last checked more than `plugins.job_search.discovery.reprobe_days` (default 30) ago, which retires dead ones into the dead cache during a normal sweep; at most `discovery.max_reprobe_per_sweep` (default 500) are re-probed per sweep, oldest first, so retirement spreads out instead of the whole universe coming due on the same day. Relatedly, a board source is no longer reported degraded for a handful of permanently-gone boards: below `discovery.degraded_failure_ratio` (default 0.25) the run logs the success rate (`greenhouse: 420/427 boards ok, 7 failed`) and reserves the degraded flag for a real outage. Row closure is unchanged — a board that failed to fetch was never, and still is not, read as "absent = closed". (#217)

- **A job found on both a company's own board and an aggregator is now recognized as one job.** Ashby and Lever postings carry no company field, so the scraper names the company after the board slug — `foosystems` — while the same job from LinkedIn is stored as `Foo Systems Inc.`. The duplicate check compared those names with only case and spacing normalized, so the two never matched: both rows sat in `jobs.csv`, and the board record never replaced the aggregator's row even though board sources are meant to win (they carry a stable URL and the full description). Company names are now compared with punctuation, common noise words (`inc`, `ltd`, `labs`, `technologies`, ...) and spacing removed, which fixes the whole class rather than one company. `plugins.job_search.scraper.company_noise_words` overrides the shipped word list. The comparison shapes the duplicate key only — the Company value shown in `jobs.csv` is never rewritten. (#219)

- **LinkedIn and Indeed searches no longer bury postings in your own city.** Those searches ran at country granularity only, so a role in your home city competed against the entire country's listings while only the top ~50 results per search term were pulled — a clean match could be listed on LinkedIn and never appear in `jobs.csv`. Each search term now also runs once per city named in `plugins.job_search.locations.countries`, where a local posting competes only with its own city. The nationwide pass still runs, so remote and unlisted-city roles are unaffected, and a country mapped to an empty city list adds no extra search. City searches are capped by `max_city_queries` (default 40) on the `linkedin`/`indeed` toggles, because the size of the request matrix is what draws rate limiting; anything skipped by the cap is reported rather than dropped silently. (#220)

### Documentation

- **Corrected several statements about discovery, retry jitter, and error handling that no longer matched the code.** `jobs discover-boards --help` (and `--full`) still described the "only never-probed slugs" sweep behavior that #217/#253 replaced with re-probe-by-age; `scheduler install`/`uninstall --help` omitted the `jobs-discover` job; and the scaffolded `.dd-config.yaml.j2` rendered the `discovery:` schedule example as `07:00`/`[sun, wed]` instead of its real default `23:59`/`[sat, tue]` (it was reusing `jobs`'s hardcoded example). `docs/commands.md` and two `_http.py` docstrings also overstated the HTTP retry jitter as doubling a wait outright — false above 15s, since the spread narrows as it nears the 30s cap; both now describe the real `min(seconds, 30 - seconds)` headroom. `docs/troubleshooting.md`, `docs/install.md`, and `CONTRIBUTING.md` no longer suggest a bare `playwright install <engine>`, which reintroduces the PATH-resolution bug #250 fixed — they lead with `daily-driver doctor --fix` instead. Also newly documented: the missing-`jobs.csv` failures in `jobs verify`/`prune`/`status` (#247), the zero-board-source warning (#243), the `Job boards` and `Jobs CSV columns` doctor checks, `discovery.py`/`closure.py`/`verify.py` in the module map, and the branch-protection ruleset gating merges into `main`/`dev`/`release/*`. (#262)

## [1.2.0] — 2026-08-13

### Added

- **New `daily-driver resume` command reattaches to the workspace's most recent Claude session.** When a `day-start`, `day-end`, or `check-in` tab is closed or lost, `resume` reopens that conversation via `claude --resume <uuid>` through the normal launcher path — so your configured interactive model, agent, and workspace `--add-dir` still apply, unlike a bare `claude -c`. With no session recorded yet it says so instead of opening an empty session; if the recorded session can no longer be resumed, claude reports that and `resume` exits with claude's code (run `day-start` to begin fresh). Every launcher now records the session it starts, so "most recent" tracks `day-start`, `day-end`, and `check-in` alike. (#199)

- **`scheduler install` and `scheduler uninstall` now take specific job names.** Pass one or more jobs — by short name (`checkin`, `day-start`, `day-end`, `jobs`) or full launchd label — to install or remove only those, e.g. `scheduler install checkin day-start` or `scheduler uninstall jobs`; with no names, both commands still act on every job as before. A selective uninstall removes only the named plists (and their state mirrors), leaving the rest in place. Naming an unknown job, or installing a job with no time configured, is a clear error instead of a silent no-op. (#194)

### Changed

- **The job fit score now weighs stated compensation, and long descriptions are no longer cut off before the pay section.** Compensation ranks between experience match and location fit — except for roles in your home city, where location still outranks pay; jobs that don't state pay are never penalized. The parsed Comp value is passed to the scorer explicitly, so salary-card pay that never appears in the description text still counts. The description sent to the fit/notes call was previously truncated at a hardcoded 500 words, which systematically hid the compensation/visa/EEO section at the end of long postings from the Criteria assessment; the cap is now `plugins.job_search.enrichment.max_description_words` (default 2000). (#203)

- **`jobs run` now fills in missing descriptions for rows whose job board can serve them.** Detail-page fetching is needs-driven: a page is fetched exactly when the row is missing a field (Comp or description) that its host can actually provide, and a fetch only ever fills blanks — it never overwrites existing data. Previously a fetch happened only when Comp was missing, so a row that arrived without a description (Workable and Workday scrape description-less) could never gain one if its Comp was already set, leaving it permanently un-scorable. LinkedIn pages are fetched only for the salary card (their descriptions come from the scrape itself), and bot-walled hosts are still never fetched. The detail phase summary now reports "N descriptions filled". Backfill is unchanged: it still fills Comp only. (#205)

- **`jobs backfill` now heals missing descriptions too, and both `jobs run` and `jobs backfill` accept `--skip-descriptions`/`-sd` to turn description fetching off.** Backfill previously relied solely on cached descriptions, so a row that scraped without one (Workable and Workday listings carry no description) could never be scored without deleting it and waiting for a re-scrape. Backfill and the run's backlog pass now fetch a missing description from the job board when that board serves one, then score the healed row in the same pass; the dry-run report and JSON gain the pending-description count (`description_needs`) and the completion summary reports `descriptions_filled`. Hosts that can't serve descriptions are never fetched for them, and a healed description persists to `descriptions.jsonl` even when no `jobs.csv` cell changed. (#206)

- **A checked posting that states no pay now shows `Not listed` in Comp instead of staying blank.** Comp reads three ways: blank means not checked yet, `Not listed` means every available source was checked (the description parsed, and the job page fetched where the board serves pay data) and the posting states none, and a value means stated pay. Marked rows stop being re-fetched on every backfill — previously the ~1,000 LinkedIn rows without pay were re-checked each run forever. A failed fetch never marks, and neither does a page that doesn't look like a real job posting — an auth wall or bot challenge served with HTTP 200 counts as a failed fetch (the row stays blank and retries); a later source that finds real pay overwrites the mark, and the fit scorer treats a marked row exactly like a blank one. A fetched description that states pay in prose now also fills Comp in the same pass instead of waiting for the next run. (#207)

- **`check-in` resume now reattaches to the workspace's most recent session, not only the morning `day-start` session.** With `claude.resume_check_in` enabled (still off by default), `check-in` reattaches to whichever session ran last — `day-start`, an earlier `check-in`, or `day-end` — sharing the same session pointer as the new `resume` command. Behavior is unchanged when the flag is off. (#199)

### Fixed

- **Compensation ranges and currency are now extracted correctly from LinkedIn descriptions.** LinkedIn descriptions arrive markdown-escaped (`$100,220\.00 \- $197,758\.00 CAD`), which collapsed extracted pay ranges to the low figure alone and dropped the currency; decimal amounts (`.00`, `$150.5K`) also broke the range match. The extractor now strips the escapes and accepts decimals, so the full range with its currency lands in the Comp column. `jobs backfill --force-update` additionally re-derives Comp from the cached description and overwrites rows the old parser got wrong (it never blanks an existing value, and a run whose only work is a comp fill or repair no longer exits early with "nothing to backfill"). (#202)

- **LinkedIn jobs whose pay lives only in the salary card now get a Comp value.** Some LinkedIn postings state pay in a structured salary widget but not in the description text; those rows stayed blank forever. The detail-page pass now fetches the LinkedIn guest page and reads that salary card (LinkedIn was previously excluded from detail fetches entirely). (#202)

- **`gather calendar` no longer drops today's and tomorrow's timed events.** icalBuddy printed near-term events with relative-date phrasing ("today at 09:30") rather than a date the parser recognized, so those events were silently discarded and never reached `day-start`, hiding fixed commitments from the plan. The calendar read now passes `-nrd` (no relative dates) so every event carries an ISO date, and the parser tolerates the literal " at " icalBuddy inserts between the date and time ("2026-07-21 at 09:30"). (#201)

- **A `jobs.csv` re-saved by Excel or Numbers no longer breaks `jobs prune`, `jobs status`, and status filtering.** Those apps prepend an invisible byte-order mark (BOM) when they save a CSV as "UTF-8", which renamed the first column from `Status` to a BOM-prefixed variant. Every status read then came back empty, so `jobs prune` archived nothing regardless of the `--older-than` date, and `jobs status` counted every row as `unknown`. Reads of `jobs.csv` (and `jobs.archive.csv`) now tolerate a leading BOM, and the next full rewrite strips it. (#195)

## [1.1.0] — 2026-07-14

### Changed

- **Remote job scraping is now scoped to your configured countries by default.** Previously `remote: true` accepted remote roles from every country, so a `plugins.job_search.locations` set up for remote-US roles still surfaced remote postings from Canada, the UK, India, and elsewhere. Remote roles that name a country outside your `countries` map are now dropped; ones that name a configured country — or name no country at all (a bare "Remote" or a city-only location) — still pass, and remote scoping is independent of the per-country city narrowing that governs onsite roles. Set `plugins.job_search.locations.remote_unlisted_countries: true` to restore the previous country-blind behavior. (#192)

- **`/daily-driver:daily-learning` is now general-purpose, not interview-only.** The first run asks what you want to practice, whether you have a preferred teaching method, and how long sessions should run, then builds a workspace-local syllabus at `<output>/daily-learning/syllabus.md`. Later runs work from that syllabus (least-recently-covered topic first), default to a lens-first teaching style — open with one unifying principle, collapse concrete instances into it, then drill — unless you asked for something else, and honor the session length you set instead of a fixed cap. Replaces the fixed day-of-week focus rotation, and moves practice logs from `<output>/interview-practice/` to `<output>/daily-learning/`.

### Fixed

- **"New South Wales" and "New England" job locations are no longer treated as the United Kingdom.** The GB sub-nation aliases ("wales", "england") matched inside those longer place names, so an Australian NSW posting was labeled "United Kingdom" in the Location column and mis-filtered against a UK location config. Both phrases now resolve to their actual country (Australia / United States) for the Location column, country detection, and remote-country scoping. (#193)

- **Scheduled `day-start` / `day-end` now reliably reach you instead of hanging.** They fired with `--launch terminal`, which tried to open an iTerm2 tab via AppleScript from the launchd background context — where the Apple Events handshake hangs (notably on a locked screen) until a 30-second timeout, so no session ever opened. Both now use `--launch notify` (the mode check-in already used): the firing posts a clickable notification and the session opens from your own session on click, where Automation permission is available. Re-run `ddr scheduler install` to pick up the updated plists.

## [1.0.2] — 2026-07-07

### Documentation

- **README now has a job-search quick start** — a minimal `plugins.job_search` config plus the `jobs discover-boards` → `jobs run` → `jobs backfill` flow — and the scraper summary lists the full current source set. Reference docs were brought back in sync with the code: the `scheduler:` block is documented as the typed schema it now is (not "freeform"), and the `days` cadence, `sources.remoteok.remoteok_tags`, the `plugins.job_search.verify` block, and the current `jobs` subcommands / `--launch` flags are all covered in `configuration.md`, `usage.md`, `commands.md`, and `cli-tree.md`. (#185)

## [1.0.1] — 2026-07-07

### Added

- **Scheduled session commands now actually run when launchd fires them.** Previously, `day-start`, `check-in`, and `day-end` silently did nothing when triggered by a launchd agent — launchd provides no terminal (TTY), so the interactive Claude session they launch could never start. The scheduler now builds plists that pass a `--launch` mode with each firing: `day-start` and `day-end` open a fresh iTerm2 tab (or Terminal.app if iTerm2 is absent) via AppleScript; `check-in` posts a clickable desktop notification that opens the session on click (via terminal-notifier if installed), or shows the manual command in an osascript alert. Check-in firings are silently suppressed while focus mode is active. Re-run `ddr scheduler install` to pick up the updated plists. (#182)

- **Scheduled jobs can now fire on specific days, not just daily.** Every schedule block takes an optional `days`: `daily` (default), `weekdays`, or a list of day names — e.g. check-in at 14:00 on weekdays only, or the jobs scrape at 23:59 on Sunday and Wednesday (`scheduler.jobs: {time: "23:59", days: [sun, wed]}`). `schedule.days` applies to both day-start and day-end. Previously every launchd job fired seven days a week with no way to narrow it. (#181)

### Fixed

- **Long runs no longer spray `^[[67;9R`-style escape garbage across the terminal.** The progress display queried the terminal's cursor position on every bar update; on a terminal answering slower than the 1-second timeout (a backgrounded or throttled window during a multi-hour `jobs run`), each late reply echoed to the screen as garbage and cascaded. The display now queries once at startup and never again mid-run, which also removes a per-update 1-second stall risk on slow terminals. (#180)

- **Role matching is now fully driven by your configured `roles` / `domain_keywords` / `seniority_keywords`.** A built-in fallback silently kept any title containing `sre`, `platform engineer`, or `site reliability engineer` regardless of what a workspace was searching for — a leftover from the tool's SRE-only origins. In a non-technical search (e.g. an administrative/HR persona) this leaked hundreds of engineering postings into `jobs.csv` off the whole-board scrapers. The fallback is gone; a title is kept only if it matches your configured roles (tier 1) or a configured domain-plus-seniority keyword pair (tier 2). SRE/Platform searches are unaffected as long as those titles appear in `roles` — the shipped SRE workspace already lists them. (#179)

- **RemoteOK tag endpoints follow your config instead of a baked-in infra set.** The scraper hardcoded its `?tags=devops/kubernetes/aws` queries, so a non-infra search got no useful targeted RemoteOK coverage. The slugs now come from `sources.remoteok.remoteok_tags` — pick tags matching your roles (an unknown slug harmlessly returns the unfiltered feed, deduped away); an empty list queries only the unfiltered feed. An SRE workspace restores the prior behaviour by setting `remoteok_tags: [devops, kubernetes, aws]`. (#179)

## [1.0.0] — 2026-07-06

### Added

- **`jobs verify` now also ages out the rows nothing can ever verify.** Indeed rows sit behind a bot wall and HN Who's Hiring rows carry comment permalinks that never die, so no URL check (and no board listing) can ever say whether those jobs are still open — previously they lingered in `jobs.csv` forever. They now close as `age-unverified` once their last affirmative liveness evidence (`Date Verified`, which scrape re-sightings keep refreshing, else `Date Found`) is `verify.unverified_age_days` old (default 30, `--unverified-age-days` per run) — a closure label honest about the weak evidence. A row a recent run re-sighted is never age-closed, and a still-live posting a scrape re-finds reopens loudly, like every verification closure. HN Jobs rows whose URL fell back to an HN permalink get the same treatment; those with real external URLs keep the stronger URL check. (#169)

- **New `jobs verify`: URL-check the rows board-diff cannot cover.** LinkedIn, Apple, We Work Remotely, RemoteOK, and HN Jobs postings never re-appear in their search windows, so their rows' liveness previously went unconfirmed forever. `jobs verify` probes each stale untriaged row's URL with a source-specific closed detector (a clean 404, LinkedIn's "No longer accepting applications" banner, RemoteOK's closed banner, We Work Remotely's delisting redirect, Apple's job-details API): live rows refresh `Date Verified`, affirmatively-closed rows get `Status: closed` + `Date Closed` and archive via `jobs prune`, and anything ambiguous (bot wall, timeout) never closes. If every checked row of a source reads closed across a real sample the source is flagged suspect and none of its closures apply, so a site redesign can never mass-close live jobs. Cadence is config-driven (`plugins.job_search.verify.reverify_days`, default 7) with `--reverify-days`, `--sources`, `--limit`, `--dry-run`, and `--json` per run; the report lands in `jobs-last-verify.json` (including any suspect-discarded closures, for the by-hand check) and shows in `jobs status`. (#168)

- **Lever rows now carry the posting's advertised pay at scrape time.** Lever's API ships a structured `salaryRange` (min/max/currency/interval) on postings that publish pay (~14% observed); the Comp column is filled directly from it — same formatting as every other source — so those rows never need a detail-page fetch, and hourly wages are labeled `/hr`, never mislabeled annual. (#162)

- **Comp now fills from the scraped description first — and Greenhouse detail-page 403s are gone.** Pay-transparency text in a job's cached description (e.g. "Base Salary: $150,000–$205,000") is parsed into the Comp column before any detail-page fetch, deliberately conservative: the figure must be salary-anchored, currency-marked, and annual-sized, else the cell stays blank rather than guessing. Greenhouse hosted pages (`job-boards.greenhouse.io`) are no longer fetched at all — the single shared host bot-walls at run volume (the source of the repeated `[detail] ... 403` warnings), its pages carry no structured data, and the description the API already delivers contains the pay text. The detail-page summary now shows the split, e.g. `212 enriched (198 from cached descriptions)`. (#161)

- **An interrupted or crashed `jobs run` now keeps every completed board's rows.** The board-backed sources (Greenhouse, Ashby, Lever, Workable, Workday) save each finished board's matched jobs to `jobs.csv` as the scrape walks the board list — the same per-unit checkpointing LinkedIn and Indeed already had. With the discovery matched cache feeding runs (~1,200 boards), a Ctrl-C, crash, or kill mid-walk previously lost the whole source's scrape; now it loses at most the one in-flight board. Board-diff closure semantics are unchanged: only fully-enumerated boards are ever diffed, so a partial run still closes nothing it shouldn't. (#160)

- **`jobs discover-boards` now sweeps Lever boards too.** The slug universe grows by ~4.4k Lever company slugs (same upstream lists, same local cache); each is probed via the public postings endpoint at the aggregator's production worker cap (30), with the standing dead-slug rule (only HTTP 404/410 is permanent; an empty live board or any transient failure retries next sweep). Matched Lever boards feed `jobs run` automatically through the matched cache, alongside your `lever_boards` pins. (#159)

- **New `lever` source: scrape Lever job boards.** Each configured board slug (`sources.lever.lever_boards`, the `<slug>` in jobs.lever.co/<slug>) is fetched in one request via Lever's public Postings API, with full plain-text descriptions (including the requirements/benefits list sections) captured at scrape time, remote roles labeled from Lever's workplace-type field so the location filter never drops them, and board-diff closure verifying stored rows against the complete listing. Like Greenhouse and Ashby, it scrapes the union of pins and the discovery matched cache minus `exclude_boards`; the sweep itself learns Lever in a follow-up. (#158)

- **`jobs run` now scrapes the boards `jobs discover-boards` found.** Each run's Greenhouse and Ashby board list is the union of your hand-pinned `greenhouse_boards`/`ashby_boards` config entries (always enumerated; rows still pass the role filter) and the discovery matched cache — no config edit needed when a sweep finds new boards. New per-platform `exclude_boards` blocklist silences a noisy or broken board even when pinned or matched. (#157)

- **New `jobs discover-boards`: find company boards for you instead of you hand-curating slugs.** Sweeps every known Greenhouse and Ashby board slug (~11.5k, seeded from the job-board-aggregator project's daily-refreshed lists with a local offline cache), probes each board's public titles listing, and caches boards with at least one role-matching title in the workspace state dir. Incremental by default (only never-probed slugs); `--full` re-probes everything so stale matches drop out; permanently-gone boards (404/410) enter a dead-slug cache and are never probed again, while rate limits and timeouts always retry next sweep. Interruption-safe (completed probes are saved). `jobs status` gains a `Discovered boards` section (boards matched, slugs swept, last sweep). The matched cache feeds `jobs run` (see the entry above). (#156)

- **`jobs status` now shows the cumulative unscored backlog** — active (`found`/`pending`) rows with no fit score yet, counted across all runs (not just the last one). Growth here means new jobs are arriving faster than the per-run fit budget can score them; raise `max_enrich_fit` or run `jobs backfill`. Note the count also includes rows with no cached description (the run summary's "awaiting description" bucket), which only a re-scrape can score — so it can sit above the run summary's `Backlog: N remaining`. `--json` gains an `unscored_backlog` key. (#154)

- **`jobs run` now verifies closure for board-backed sources (board-diff).** Greenhouse, Ashby, Workable, and Workday scrapes already fetch each company's complete current listing; a stored job absent from a successfully-fetched listing on TWO consecutive runs is marked `Status: closed` with a `Date Closed` stamp and a Notes annotation — at zero extra request cost. Guards: the diff runs against the raw listing before role filtering (a retitled job is not "gone"), only boards actually enumerated this run count (a removed or failed board closes nothing), partial/page-capped listings are ignored, and only untriaged rows (`found`/`pending`) are touched. Closed rows leave for the archive via `jobs prune` and can resurface loudly as `Reopened` if the closure was wrong. The run summary shows `Closed: N verified gone` and the manifest gains `closed_verified`. (#149)

- **`jobs run` now reports saturated queries — truncated coverage is never silent.** A search query that returns its full per-query cap saw only part of its window; the run summary now prints a `Saturated` warning naming the affected source and queries, and the manifest gains a `saturated_queries` key (source, query, returned/requested, kind). Detects the configured cap on LinkedIn/Indeed queries, LinkedIn's ~100-per-IP rate-limit plateau, Workday's page ceiling, and Apple's scroll cap. Detection only — nothing about the scrape itself changes. (#144)

- **`jobs run` now finishes the never-enriched backlog.** After enriching the run's new rows, pre-existing rows with no `Date Enriched` (status `found`/`pending`) are scored in place using the cached descriptions — so a run after `--no-enrich` (or an interrupted run) picks up where it left off instead of silently enriching nothing. New rows keep fit-budget priority; the backlog spends only the leftover budget, the summary shows `Backlog: N scored, M remaining`, and the run manifest gains `backlog_enriched` / `backlog_remaining`. Row order in `jobs.csv` and the `new_jobs` count are unaffected. (#142)

- **`jobs backfill --cooldown-hours missing`** (and config `plugins.job_search.enrichment.force_recook_cooldown_hours: missing`): under `--force-update`, re-enrich only rows that have no enrichment timestamp yet — useful for catching rows enriched before the `Date Enriched` column existed without re-scoring everything. `--cooldown-hours` now accepts a non-negative integer (hours) or `missing`; `0` still disables the cooldown. Set the config value to `missing` to make it the default.

### Changed

- **When the same job arrives from both an aggregator and its company's job board, the board record now wins.** The same posting often reaches `jobs.csv` twice — once via LinkedIn/Indeed or a feed, once via the company's Greenhouse/Ashby/Lever/Workable/Workday board — and first-scraper-wins dedup usually kept the aggregator row (fast feeds finish before multi-board walks). The stored row now upgrades in place to the board record's Source and Link: board URLs stay reachable (no LinkedIn signup wall) and board-diff closure can actually verify them. Applies whether the aggregator row landed this run or any earlier run. Untriaged rows only — a row you've applied to or triaged never changes under you (it still gets its Date Verified freshness bump, which cross-source re-sightings previously missed entirely). A blank Comp also fills from the board record when it carries pay; board-to-board duplicates keep first-wins; there is no downgrade path. The run summary shows `Upgraded: N` and the manifest gains an `upgraded` count. (#164)

- **`locations.countries` is now a per-country city map — city-level location filtering.** `countries: {CA: [Vancouver, Victoria], US: []}` narrows a country to the listed cities (matched whole-word against the scraped location string; the bare country name no longer passes for a city-narrowed country), while an empty list keeps the whole-country behavior; remote jobs pass regardless when `remote: true`. The fit-scoring prompt states the same city scope. Hard break from the flat `countries: [CA, US]` list, no migration: wrap each code as a map key with `[]` to keep today's behavior. (#155)

- **Archived jobs now suppress re-discovery based on WHY they left.** Rows you triaged (dropped, rejected, skipped) still never come back: their URL is blocked forever, and their company+role pairing is blocked for 45 days (so a genuinely re-posted role under a new URL resurfaces after a cooling-off period instead of being invisible forever). Rows the system verified as closed (`Status: closed` — written by board-diff closure and `jobs verify`) block nothing: if a "closed" job shows up in a scrape again, it is re-added and loudly announced as `Reopened` in the log and run summary, so a false-positive closure heals itself instead of burying a live job. (#148)

- **jobs.csv schema: `Date Last Seen` is now `Date Verified`, and a `Date Closed` column was added** (14 -> 15 columns). `Date Verified` records the last date a job was affirmatively confirmed live (a scrape re-sighting, a board-diff pass, or a `jobs verify` URL check), and `jobs prune --older-than` ages from it. `Date Closed` is written when verification finds a posting gone. There is no automatic migration: an old-schema file (pre-1.0 `Date Last Seen` header) should be fixed by hand (rename the header cell, append an empty `Date Closed` column) or the workspace restarted fresh. (#145)

- **The `Date Enriched` timestamp is now written in local time** (the machine's timezone, e.g. PST) instead of UTC, so `jobs.csv` reads in your own clock. It stays timezone-aware, so the force-update cooldown comparison is unaffected; existing UTC timestamps continue to work.

- **`jobs backfill` no longer fetches job descriptions over the network — it relies entirely on the `descriptions.jsonl` cache.** Descriptions are now captured only at scrape time (`jobs run`): each source that ships a description does so in its listing/API/RSS payload, and the detail-page enricher fills the rest. During `backfill`, a row whose description is already cached is fully (re-)enriched, while a row with no cached description is left un-scored and reported in a warning (rather than triggering a network fetch). This makes `backfill --force-update` fast and quiet instead of re-hitting thousands of (mostly signup-walled) LinkedIn pages every run. The detail-page fetch still runs during backfill to fill missing `comp`, but no longer writes descriptions there. (#135)

### Removed

- **The dedicated anonymous LinkedIn description fetcher is removed.** LinkedIn descriptions are captured by JobSpy at scrape time (it fetches the same login-free `linkedin.com/jobs/view/<id>` page), so the separate enrichment-time fetcher recovered nothing JobSpy couldn't and mostly hit the signup wall. LinkedIn descriptions now come solely from the scrape.

### Fixed

- **Remote Ashby postings are no longer dropped by city-level location filtering.** Ashby's API often reports a remote posting's location as a bare country ("Canada") while carrying the remote fact in separate `isRemote`/`workplaceType` fields the scraper ignored — so a city-narrowed country in `locations.countries` silently dropped remote roles (observed live: Docker's remote-Canada Staff Infrastructure posting). The remote flag now folds into the location string ("Canada (Remote)"), the same treatment Lever's `workplaceType` already gets, so `remote: true` admits these rows. (#167)

- **The scaffolded workspace config template now documents the Lever source.** The template shipped to new workspaces (`daily-driver init`) was generated before the `lever` source existed, so a fresh config had no `lever:` block to uncomment — and an absent source toggle means the source never runs. The template is regenerated, and the pre-commit freshness check now also watches plugin config modules so a future source addition cannot ship with a stale template again. (#166)

- **US-state and Canadian-province abbreviations no longer become the wrong country in the Location column.** Location normalization resolved any standalone 2-letter token as an ISO country code, so "San Francisco, CA" persisted as "Canada, San Francisco" (likewise MA→Morocco, IL→Israel, PA→Panama, SK→Slovakia, PE→Peru...) — and the fit-scoring prompt read the wrong country, skewing scores and notes. Subdivision postal codes now pass through verbatim; a Location cell either names a real country or keeps the original text, never a minted wrong one. Unambiguous codes ("Remote (US)", "London, UK") still resolve. The accepted cost: a bare 2-letter code that genuinely means a country but collides with a subdivision code (e.g. "Berlin, DE", "Bangalore, IN") no longer resolves either — the cell keeps the original text, and spelled-out country names are unaffected. Rows persisted before this fix keep their stored Location — re-verify any country-first cell whose city contradicts it. (#163)

- **A failed Greenhouse board now marks the source degraded instead of looking like a clean scrape.** Greenhouse silently skipped a board whose fetch failed (transient 404, timeout), so its jobs were simply missing from an apparently healthy run. It now reports partial results the same way Ashby/Workable/Workday do: the run summary and manifest list the source as degraded, naming the failed boards, while successful boards' jobs are kept. Also a safety prerequisite for board-diff closure, which must never read a failed board's rows as "gone". (#146)

- **`jobs run --no-enrich` no longer silently drops the descriptions it scraped.** The sidecar description store is only written on a flush, and a `--no-enrich` run used to flush only when it re-sighted a known row — a fresh `--no-enrich` run threw away every scraped description, leaving the follow-up run (and `jobs backfill`) nothing to score from. Scrape-captured descriptions now always persist. (#142)

- **`jobs run` now refreshes `Date Verified` for jobs it re-sees** (the column shipped as `Date Last Seen` in #136 and was renamed before release — see the schema entry above), so the cell reflects when a job was last confirmed live rather than first discovery. `jobs prune --older-than` now ages from last-sighting; rows no longer returned by a scrape age out as stale. Re-sighting is a scrape fact, so it also applies under `--no-enrich`. The end-of-run summary is now split into two labeled funnels, `Scraping` (found/new/known/re-seen split) and `Enrichment` (Fit/Notes), and `-v` logs each row whose freshness date or description was updated. (#136)

- **`jobs run` now heals a missing description for an already-known row** when a scrape re-returns one (e.g. Indeed via JobSpy, bot-walled at enrichment time), folding it into `descriptions.jsonl` so the next `jobs backfill` can score it. Fill-only; an existing cached description is never overwritten. (#136)

## [0.3.0] — 2026-07-02

### Fixed

- **Captured/piped output no longer splits tokens across lines**: the stderr log console hard-wrapped at the detected terminal width, which could break a path or command mid-word (e.g. `jobs-last-run.json` -> `jobs-la` / `st-run.json`) in redirected or piped output, and made width-dependent test assertions flake. It now soft-wraps when stderr is not a TTY; interactive terminals and the live progress display are unchanged. (#129)

### Added

- **Job descriptions persist to a `descriptions.jsonl` sidecar and are reused on re-runs**: scraped and enrichment-fetched job descriptions are now written to `descriptions.jsonl` beside `jobs.csv` (keyed by URL) and rehydrated when `jobs backfill` loads existing rows. Previously a description lived only in memory and was dropped on every write, so each backfill re-fetched it (re-hitting LinkedIn/Indeed, often signup-walled) and fell back to weak fit-only enrichment. Now a description is fetched at most once and reused on every subsequent run. LinkedIn description fetching (the login-free `linkedin.com/jobs/view/<id>` page) is now automatic whenever fit/notes enrichment runs — fill-missing-only, politely throttled, and self-limiting after a run of consecutive signup-walls. `jobs.csv` is unchanged (the description text stays out of the CSV). (#128)

- **Wider description coverage and automatic sidecar cleanup**: the RemoteOK, We Work Remotely, and HN "Who is hiring?" sources now keep the posting body they already fetch at scrape time (previously discarded), so those rows get full Fit/Notes scoring instead of title-only enrichment. The `descriptions.jsonl` sidecar is now reconciled against the live `jobs.csv` at the start of every `jobs run` and `jobs backfill` and during `jobs prune`: entries whose row was deleted or pruned are dropped (the store is a pure cache keyed by live URL), so the file no longer grows without bound. `jobs backfill --dry-run` reports the count it would remove without writing. Apple detail pages are a client-rendered single-page app with no server-rendered description, so they are now skipped for description fetching rather than retried futilely.

- **`calendar sync` writes your daily plan to the macOS Calendar**: once the day-start session finishes writing the plan file, `daily-driver calendar sync` reads each `plan_items` entry that has an `HH:MM-HH:MM` time block and creates a matching event in a local Calendar. It is macOS-only, opt-in (set `calendar.sync_enabled: true` and `calendar.plan_calendar_name` in `.dd-config.yaml`), and idempotent — every event it writes is tagged `daily-plan:<date>`, so re-running replaces that day's events rather than duplicating them. The write goes through `osascript` with all plan content passed as arguments (never interpolated into the AppleScript), and the whole step is best-effort: a missing calendar, a permission prompt, or a non-macOS host degrades to a clean no-op and never blocks the planning session. The day-start slash command runs it as its final step.

- **`--json` on `doctor`, `jobs backfill`, `jobs prune`, and `tracker prune`**: four commands that emitted only human output now offer a `-j`/`--json` flag using the same `{"schema": 1, "data": ...}` envelope as the rest of the surface. `doctor --json` returns the per-check results (name, status, detail, fix hint) plus the overall `exit_code`; `jobs backfill --json` returns the completion summary (rows considered, skipped, Fit/Notes needed before/after, enriched delta, elapsed seconds); `jobs prune --json` and `tracker prune --json` return the candidate/removed set and the archived/removed count. Each `--json` run suppresses the Rich table (and, for `jobs backfill`, the live progress block) so stdout carries only the JSON object.

- **`tracker.terminal_statuses` extends the terminal-status set**: a workspace can now name extra closing states (e.g. `cancelled`) that are merged with the built-ins (`done`, `ruled-out`, `dropped`, `rejected`, `closed`). Entries in any terminal status are excluded from `status` stalled detection and `tracker follow-ups`, so a custom closing state no longer lingers as a persistent false-positive. Built-in terminal statuses cannot be removed, and values are normalized like other statuses.

- **`jobs backfill --force-update`**: re-enriches every eligible row and OVERWRITES its Fit, Notes, and Remote, instead of the default fill-missing-only behavior that only touches empty cells. Useful after editing `context.md` or your roles when you want existing scores refreshed. Eligibility is now an allowlist — only rows still in the active funnel (`found` or `pending`) are ever (re-)enriched; any triaged status (`applied`, `interviewing`, `rejected`, `dropped`, `closed`, `skipped`) or a blank status is always left untouched, whether or not `--force-update` is set. The pass remains bounded by `--limit` / the configured `max_enrich_fit` cap. `--dry-run` reports the would-overwrite count.

- **`jobs backfill --cooldown-hours N`**: with `--force-update`, skips rows re-enriched within the last `N` hours (a new `Date Enriched` column tracks this), so an interrupted force-update run resumes instead of re-spending LLM calls on rows it already just redid. Defaults to the new config `plugins.job_search.enrichment.force_recook_cooldown_hours` (24h); `0` disables the cooldown and restores the prior always-overwrite behavior. Has no effect without `--force-update`.

- **Workday board source**: a new `workday` scraper source pulls postings from any company's Workday careers site via its public search API. Each entry under `plugins.job_search.sources.workday.workday_boards` names the three parts of a Workday URL (`tenant`, `host`, `site`) plus an optional `company` display-name override; the source paginates the board and filters to your configured roles. Enable it with `enabled: true`, or select it on a single run with `jobs run -S workday`. (#121)

- **Workable board source**: a new `workable` scraper source pulls postings from any company's Workable account via the public widget API (`apply.workable.com/<slug>`). List the company slugs under `plugins.job_search.sources.workable.workable_accounts` (e.g. `huggingface`); each account is fetched in one request and filtered to your configured roles, mirroring the Greenhouse and Ashby sources. Enable it with `enabled: true`, or select it on a single run with `jobs run -S workable`. (#120)

- **`ai.interactive.model` sets the default model for the interactive launchers**: `day-start`, `day-end`, and `check-in` now read a default claude model from `ai.interactive.model`, so you no longer have to pass `--model` every time. It is a model-only block — these commands are claude-only, so there is no `provider` field (setting `ai.interactive.provider` is rejected at config-load rather than silently ignored) — and it deliberately does not inherit the global `ai.model` (which may name an ollama tag the claude CLI cannot run). A `--model` flag on the command still wins. (#119)

- **Per-task AI provider/model routing**: every headless AI task (`summary`, `voice-update`, and the job-search enrichment passes) now resolves its provider and model through a fallback chain — task/phase override → domain default → global `ai:` default → claude. Set `ai.provider: ollama` (and optionally `ai.model:`) once to route the whole app to a local model, or mix per task (e.g. keep `summary` on claude while enrichment runs on ollama, with a different model per enrichment phase). `voice-update` gains routing too (claude keeps its workspace/session context; other providers use the plain dispatch path). Omitting the new fields keeps the prior claude-only behavior. Also fixes `ai.summary.model` being ignored on the claude path. (#116)

- **`tracker update` can now edit title, link, and due date**: the `update` action gained `-T`/`--title`, `-l`/`--link`, and `-d`/`--due` flags, matching `tracker add`, so these fields no longer require hand-editing `tracker.yaml`. (#115)

- **`paths tracker`**: resolves and prints the workspace `tracker.yaml` path, and the path is included in the `paths --json` payload under the `tracker` key. (#115)

- **`help statuses` shows the job lifecycle**: the statuses reference now lists the `job`-category recommended statuses (`found`, `skipped`, `applied`, `interviewing`, `rejected`, `dropped`, `closed`) alongside the general recommended set, in both text and `--json` output. (#115)

- **AshbyHQ board source**: a new `ashby` scraper source pulls postings from any company's AshbyHQ board via the public Job Posting API (`jobs.ashbyhq.com/<slug>`). List the company slugs under `plugins.job_search.sources.ashby.ashby_boards` (slugs are case-sensitive, e.g. `Notion`); each board is fetched in one request and filtered to your configured roles, mirroring the Greenhouse source. Enable it with `enabled: true`, or select it on a single run with `jobs run -S ashby`. (#111)

### Changed

- **BREAKING: the `plugins.job_search.enrichment.fetch_linkedin_descriptions` config knob is removed.** LinkedIn description fetching is now always on whenever fit/notes enrichment runs, so the opt-in toggle is gone (an `extra="forbid"` config rejects it). Workspaces that set it must drop the key. (#128)

- **Detail-page skip reasons are now per-source in the run summary.** The catch-all `blocked host` label (which hid three unrelated causes) is replaced with the real cause per host: `linkedin: from scrape`, `indeed: bot-walled`, `hn: rate-limited`. (#128)

- **Jobs with no obtainable description are left un-scored instead of scored `5`.** When a row has no description (e.g. a signup-walled LinkedIn posting), the fit/notes pass now skips the LLM call entirely and leaves Fit and Notes blank rather than assigning a placeholder `fit=5`. The count is reported in the run summary and a warning; the row stays eligible to enrich later. To retry, delete the row so a future scrape re-fetches it. (#128)

- **Enrichment sends the candidate context once per run instead of with every job, via prompt caching.** The fit/notes pass previously embedded the full `context.md` (plus persona, locations, and scoring instructions) into every per-job prompt, re-sending it for all N jobs. That static block is now passed as the provider's system prompt — identical across the run — so on the `claude` path Claude Code prompt-caches it server-side and reprocesses it once per run instead of every job (the bulk of each call is then a cache read), and on the `ollama` path it rides the native `system` field. Same enrichment output; materially lower latency and usage-limit consumption on large runs. No config change.

- **BREAKING: `jobs run --json` now wraps the run manifest in the standard envelope.** It previously re-emitted the on-disk `jobs-last-run.json` verbatim at the top level; it now prints `{"schema": 1, "data": <manifest>}` to match every other `--json` command. Scripts that read fields like `.new_jobs` directly must now read `.data.new_jobs`. An unreadable manifest emits `{"schema": 1, "data": null}` (was `{}`). No compat shim.

- **`doctor` renders its results table to stdout**: the check-results table previously went to stderr, the lone outlier against `status`, `tracker`, and `jobs` (which all put data tables on stdout). It now follows the single table-stream convention — data tables to stdout, status/action lines to stderr — so `daily-driver doctor | ...` captures the table.

- **BREAKING: company-info enrichment removed — `jobs.csv` drops two columns and enrichment is now a single fit/notes pass.** The Product/Purpose and GD Rating columns are gone (the header falls from 15 to 13 columns), and with them the entire per-company enrichment pass: the `plugins.job_search.enrichment.enrich_product`, `enrich_gd_rating`, and `max_enrich_companies` config knobs and the `company_info` provider/model route are removed (an `extra="forbid"` config rejects them). Enrichment now runs one LLM pass — `fit_notes` (Fit, Notes, remote judgment, criteria) — instead of two. Older `jobs.csv` files keep loading; the two dropped columns are not carried forward on the next rewrite. No compat shim — workspace configs that set the removed knobs must drop them.

- **`voice-update --append` now merges only new observations instead of regenerating the whole profile**: append mode asks the model for just the new, non-redundant observations (as structured section/bullet items) and merges them into the existing `voice-profile.md` deterministically — each bullet added under its matching section, with new sections created as needed and duplicates skipped. Existing content is never regenerated, removing the failure mode where the model subtly altered or summarized the profile while "preserving" it. If the samples reveal nothing new, the profile is left untouched; unparseable model output is rejected with the original intact. `--replace` (full rewrite) is unchanged. (#122)

- **`tracker follow-ups` hides finished work**: entries in a terminal status (`done`, `ruled-out`, `dropped`, `rejected`, `closed`) are excluded from `follow-ups` even when they still carry a next action, so the list reflects only work that can still progress. (#115)

### Removed

- **`jobs run` no longer posts a desktop notification for new jobs**: a completed scrape that added rows used to fire a macOS "N new jobs found" notification. That has been removed — the run's summary output (and `jobs status`) is the only report. `jobs.csv` and every other behavior are unchanged.

### Fixed

- **`init` summary survives `-q`**: the post-scaffold summary (`Initialized workspace at ... / Created / Skipped / Generated`) was emitted via `Console.info`, which quiet mode silences — so `daily-driver init -q` confirmed nothing was written. The summary is now a write-confirmation that prints regardless of `-q` (still on stderr).

- **`daily-driver help` lists every `jobs` subcommand**: the commands reference summarized `jobs` as `(run, status, prune)`, omitting `backfill` and `promote`. It now names all five (`run, backfill, promote, status, prune`).

- **`gather calendar` no longer drops the end time of timed events**: a single-line dated range from icalBuddy (e.g. `2026-04-21 10:00 - 11:00`) captured only the start, leaving `end` empty for every real timed event. The parser now recovers the second time on the line — whether a bare `HH:MM` or a repeated full datetime — so events carry their duration.

- **`ai.ollama.timeout` now actually bounds ollama `summary` and `voice-update` runs**: the configured ollama timeout was silently ignored because both commands always passed their `--timeout` value (default 180s) down the dispatch path, shadowing the knob. The ollama route is now governed by `ai.ollama.timeout` (giving slower local models the headroom the knob promises), while `--timeout` still bounds the claude route; the `--timeout` help text now names both routes. `voice-update` also reads, merges, and writes the profile entirely under its lock — closing a window where a concurrent edit landing during the model call could be lost — and its lock sentinel moved out of the user-visible output directory into the workspace state directory.

- **`jobs run` no longer reports a partial or all-failed source as a clean "0 found"**: a source whose scrape was incomplete — a Workday board that lost connectivity mid-pagination, or an Ashby/Workable/Workday run where one or more board/account requests failed — used to return its partial (or empty) result and read as a healthy success, indistinguishable from "no roles matched". Such a source is now tracked as DEGRADED (distinct from a hard-failed source): its rows are still kept, but it is called out in the end-of-run summary, surfaced in `jobs status`, and recorded under a new `sources_degraded` field in the `jobs-last-run.json` manifest.

- **Workday pagination no longer skips postings after a short page**: the offset now advances by the number of postings actually returned rather than the fixed requested page size, so a Workday board that returns a shorter-than-requested non-final page is walked completely instead of skipping the gap.

- **`jobs run` no longer reverts a concurrent `prune` or hand-edit**: a run releases the workspace lock for the long scrape/enrich phase, so a `jobs prune` (or a hand-edit of `jobs.csv`) during that window could be silently undone — pruned rows came back and status edits were reverted — because each save replayed the row snapshot captured at run start. Saves now re-read `jobs.csv` under the lock and merge by identity (Link URL, falling back to company/role), so rows another command removed stay removed and field edits the run did not make survive, while this run's enrichment is layered on top.

- **Calendar gather no longer collapses the whole calendar into one event**: `gather calendar` (and the calendar context behind `day-start` / `check-in`) split events on blank lines, but icalBuddy 1.10.x with the app's flags prints events with no blank line between them — so every event was merged into a single garbage entry. Events are now grouped by their unindented title line, which parses each event correctly and also keeps a wrapped multi-line location attached to its event. (#123)

- **`voice-update` no longer risks clobbering your voice profile**: the default `--append` mode now backs up the existing `voice-profile.md` to `.bak` before writing (previously only `--replace` did), and it refuses to write when the model returns content materially shorter than the current profile — the failure mode that silently replaced a full profile with a short summary. A backup, lock, or write error now reports a clear message and leaves the original profile untouched, instead of surfacing a raw traceback. (#114)

- **HN "Who is hiring?" source falls back to the most-recent thread**: when no thread title matches the current month exactly (e.g. the new month's thread is not yet titled, or the clock is off), the source now uses the most-recent "who is hiring?" story instead of returning nothing. The exact month match still wins when present. (#113)

- **Calendar all-day events are no longer dropped**: an all-day event (a bare date line with no time, from icalBuddy) now records a start at midnight instead of being skipped as unparseable. (#113)

- **Calendar date tracking ignores stray digits**: the per-day date context now reads only genuine date lines (a bare date or date+time at the start of a line), so digits inside a URL or title can no longer corrupt the date of later events. (#113)

- **A second concurrent `jobs run` / `backfill` / `prune` no longer hangs silently**: when one jobs command is already writing the workspace, a second one now prints a visible `Another jobs command is writing the workspace; waiting for it to finish...` notice the moment it has to wait, instead of parking with zero output (which read as frozen). The top-level commands wait up to 10 minutes and then give up with a clear message rather than blocking forever; an uncontended run prints no notice. `--json` stdout stays clean (the notice goes to stderr). (#118)

## [0.2.0] — 2026-06-16

### Added

- **Total run time in the completion summary**: `jobs run` and `jobs backfill` end with the wall-clock duration (e.g. `Total run time: 4h 16m.`), so a long run's cost is visible at a glance. (0d953ae)

- **A Ctrl-C / `SIGTERM` during scraping now keeps the in-flight sources' results.** Previously an interrupt mid-scrape kept only the sources that had fully finished; the source still scraping lost everything it had fetched. Now the first interrupt asks every running source to stop at its next natural unit boundary — one search for LinkedIn/Indeed, one board for Greenhouse, one category for We Work Remotely, one fetch for the HN/RemoteOK sources, one country for Apple — and return what it already has. Those rows are deduped and appended to `jobs.csv`, the run is marked interrupted (`phase_reached=scraping`) in `jobs-last-run.json`, and it exits `130` (`SIGINT`) / `143` (`SIGTERM`). An interrupt during scraping skips enrichment entirely (fill those rows later with `jobs backfill`). A second Ctrl-C is the escape hatch: it quits immediately and abandons the in-flight work. (#102)

- **The slow board sources checkpoint to `jobs.csv` per search unit.** LinkedIn and Indeed (the only multi-hour sources) now hand each finished search unit (one search term × country) straight to `jobs.csv` as it completes, instead of accumulating the whole source in memory and writing it once at the end. A crash, `kill`, or power loss two hours into a LinkedIn scrape now keeps every completed unit — the loss window is the one in-flight unit, not the whole source. The fast single-call sources (RemoteOK, the HN sources, Greenhouse, We Work Remotely, Apple) still append once when they finish; their crash-loss window is seconds. (#102)

- **`jobs promote <url-or-company>`**: promote a `jobs.csv` row into a tracker `job` entry when it needs active driving (interviews, follow-ups). The selector is the row's Link URL (exact match, the primary path) or an unambiguous case-insensitive substring of Company; an ambiguous or unmatched substring lists the candidates and exits `1`. The entry is titled `<Company> -- <Role>`, carries the job URL as both its `link` and an `extras` key (with `company`, `role`, `source`), and takes the row's Status when it is a recognized job status — a blank or unknown Status falls back to `applied`. The URL is the durable key, so promoting the same row twice is idempotent (`already promoted as <id>`, exit `0`). Promotion never mutates `jobs.csv` — the row's Status is yours to drive by hand. `-n` / `--dry-run` prints what would be created and writes nothing. (#100)

- **`jobs run --json`**: after the run, emits the run manifest (`jobs-last-run.json` content) to stdout for scripting. The live progress block is suppressed and all diagnostics stay on stderr, so stdout is clean JSON you can pipe into `jq`. Mutually exclusive with `--dry-run`; an interrupted run still emits the manifest (exit `130` / `143`). (#99)

- **One status vocabulary across the tracker and `jobs.csv`**: status spelling is now normalized everywhere (case-folded, underscores and spaces turned into hyphens), so `ruled_out`, `Ruled Out`, and `ruled-out` are the same status — spelling only, never meaning. The `jobs.csv` `Status` column shares the tracker's recommended-status machinery; the job-search set is `found`, `skipped`, `applied`, `interviewing`, `rejected`, `dropped`, `closed`. `jobs backfill` and `jobs prune` canonicalize the spelling of any row they already rewrite and now print a one-line notice when they do (e.g. `Canonicalized 3 status spelling(s) (e.g. Ruled_Out -> ruled-out)`); a deliberately blank `Status` stays blank rather than being relabelled `found`. A status outside the recommended set logs one WARNING naming the offending values — meaningful for hand-edited cells and `backfill`/`prune` over older data, since a normal `jobs run` writes `found` for every new row. The new `tracker.extra_statuses` config list extends the tracker's recommended set without warnings. (#98)

- **`jobs backfill` is now a first-class subcommand** for re-enriching empty fields on existing `jobs.csv` rows. It shares the same enrichment driver as `jobs run` — a `Job backfill` live progress block with the Detail pages / Company products / Fit and notes phase rows, the overlapped product + fit/notes coordinator under one shared concurrency cap, periodic saves every ~25 results, and the ollama reachability preflight before any LLM call. `-n` / `--dry-run` reports the per-phase would-enrich counts and makes no LLM calls and no writes; `--limit N` caps LLM spend by bounding both the product and fit/notes budgets at `N`. A pre-mutation backup is written under `backups/`, and a Ctrl-C or `SIGTERM` saves partial progress (exit `130` / `143`). (#97)

- **`jobs run` is crash- and interrupt-resilient**: the run now writes to `jobs.csv` as it works instead of holding everything in memory until one append at the end. Each source's new rows are appended as that source finishes, and enrichment rewrites the file after each phase and periodically within the long LLM phases. A Ctrl-C, a scheduled-run `SIGTERM`, or a crash drains in-flight work, saves it, and exits; run `jobs backfill` to finish the empty fields. A graceful stop during scraping now keeps the in-flight sources' partial results too (see the separate entry below), so nothing fetched is lost beyond the current in-flight unit. `SIGTERM` now joins the graceful path (it was previously unhandled): exit `130` for `SIGINT` (Ctrl-C), `143` for `SIGTERM`. While an Apple scrape runs, the earlier sources' rows enrich concurrently so the run finishes sooner. `jobs-last-run.json` gains `phase_reached` and `interrupted` (written on every exit, so `jobs status` never shows a stale "complete"), and `jobs status` prints a recovery line when the last run was cut short. If a source can't be written it is marked failed and the rest of the run continues; if periodic saves hit a disk error the run warns and retries the save at the end rather than failing silently. `--dry-run` is unchanged (in-memory, no writes). (#93)

- **Ollama preflight at `jobs run` start**: when enrichment routes to ollama and at least one LLM pass is on, the run pings the server once (a short 3s reachability probe) before the per-job enrichment loop. If the server is unreachable or the configured model is not pulled, the product / fit / notes passes are skipped with a single warning naming the endpoint or model — instead of letting each job burn a full per-call timeout against a down server. Detail-page enrichment (plain HTTP) still runs, the scraped rows are still appended, and the run manifest records zero LLM enrichment counters; fill the empty rows later with `jobs backfill`. The claude provider is unaffected. (#92)

- **`Remote` column in `jobs.csv`** (immediately after `Location`): records whether a job is `remote`, `hybrid`, `onsite`, or blank. A free heuristic fills `remote` at scrape time when the raw location or title carries a remote token (so `--no-enrich` runs still get it); the fit/notes LLM pass refines it to a definite `remote`/`hybrid`/`onsite` from the description at no extra cost, gated by the new `plugins.job_search.enrichment.enrich_is_remote` toggle (default `true`). Hand-entered values are preserved verbatim and never overwritten by a blank or unrecognized answer. Older `jobs.csv` files without a `Remote` column read with a blank `Remote`; the column is added on the next rewrite. (#91)

- **Per-request `num_ctx` for ollama enrichment**: each ollama call now sends an `options.num_ctx` sized to the prompt (estimated tokens + output headroom, floored at 4096, capped at 16384). Ollama's effective context default is machine-dependent and silently truncates longer prompts; sizing it per request keeps enrichment prompts from being cut off. (#90)

- **`plugins.job_search.enrichment.enrich_product` toggle** (default `true`): gates the company Product/Purpose lookup independently of the Glassdoor rating. The two share one LLM call per company; with both `enrich_product` and `enrich_gd_rating` off the company pass is skipped entirely, and with only one on the prompt asks for and writes only that field. (#90)

- **Detail-phase skip breakdown**: the `jobs run` detail phase summary now itemizes why pages were skipped, e.g. `0 enriched, 7 skipped (5 already complete, 2 blocked host)`, instead of a bare skip count. (#90)

- **`jobs run --no-enrich`**: scrape, dedup, location-filter, and append rows without running any enrichment — skips detail pages, company products, and fit/notes (no enrichment bars, no detail-page or LLM calls). For fast, cheap runs; fill the empty fields later with `jobs backfill`. (#89)

- **Selectable Playwright browser engine**: `plugins.job_search.scraper.browser` (`firefox` default, or `chromium`/`webkit`) chooses the engine for browser-driven sources (Apple). The launcher resolves it via `getattr(pw, engine).launch(...)`, the `Literal` field rejects unknown engines at config-load, and `doctor` / `doctor --fix` check and install whichever engine is configured rather than always Firefox. (#68)

- **`enlighten` runtime dependency** (reverses the earlier "no enlighten" decision): the `jobs run` live display is now built on enlighten's terminal scroll region instead of Rich's `Progress`. Rich is unchanged for every other table (`status`, `tracker`, `doctor`, dry-run output).

### Removed

- **`jobs run --backfill` is removed** in favor of the dedicated `jobs backfill` subcommand (hard break, no alias). The `--backfill` flag, its routing, and its interrupt special-case on `jobs run` are gone; the recovery hints in `jobs status`, the ollama preflight warnings, and the `--no-enrich` help now point at `jobs backfill`. (#97)

- **Google (Google for Jobs) source dropped.** It's broken upstream in `python-jobspy` 1.1.82: Google for Jobs results load via a JS + anti-abuse token flow, so JobSpy's plain HTTP request gets a shell with no job data and returns 0 (verified with a real Google-Jobs search-box query). It also mostly aggregated boards we already scrape directly. The `google` source id, its `sources.jobspy.google` toggle, and the `scrape_jobspy_google` adapter are removed; `jobs run -S google` and `google: true` in config are no longer valid.

### Changed

- **`jobs run` exit code now reflects partial success.** It exits `0` only when every source succeeded and persistence was clean; it exits `1` when any source failed or when periodic saves degraded during the run — even if the final save recovered the data on disk — so a scripted or scheduled caller can tell a fully clean run from a degraded one. (#99)

- **`jobs run` live progress block shows the company currently being enriched.** The Company products and Fit and notes phase bars now fold the company name into their label as each job is processed, so a long enrichment phase shows live which work it is doing rather than only a count. A per-job enrichment failure now logs a one-line summary at `-v` (INFO), so a single failed job is identifiable without `-vv`. (#99)

- **`init` surfaces a broken config template on the terminal.** When the bundled `.dd-config.yaml` template can't be rendered, `init` now warns on the terminal (not just in the log) that it wrote a minimal fallback config with job-search settings absent; when the packaged template is missing entirely (a broken install), `init` fails loudly instead of silently scaffolding a half-configured workspace. (#99)

- **`jobs.csv` `Location` is now geography-only, country-first for newly scraped rows.** Each value is normalized to a canonical full country name first, then the city/region remainder in original order (e.g. `Amsterdam, North Holland, Netherlands` becomes `Netherlands, Amsterdam, North Holland`). Remote tokens are stripped from `Location` (remote-ness now lives in the `Remote` column), so a remote-only posting has a blank `Location` instead of the literal `Remote` — including parenthesised and connective forms (`Remote (US)` becomes `United States`, `San Francisco or Remote` becomes `San Francisco`). When a string names more than one country (`US or Canada`), the first in text order wins and the connective + later country are dropped. When the scraped text names no country, the per-search country a source knows (LinkedIn/Indeed, Apple) supplies it. Only new rows are normalized — stored `Location` values in an existing `jobs.csv` are read faithfully and left as-is (no auto-migration). The location allow-list filter is unaffected — it still runs on the raw scraped text. (#91)

- **`jobs.csv` column order changed**: `Remote` is inserted immediately after `Location`, and `Product/Purpose` moves to immediately after `Notes`. Reads are header-name-based, so files written in the old order still load; they adopt the new order on the next rewrite. Unknown / hand-added columns (e.g. a user's own `Priority`) are carried through a `jobs backfill` rewrite verbatim, positionally — both the header label (appended after the canonical columns) and every cell, even on rows with a blank or duplicate Link. Stored cell values are not otherwise changed. (#91)

- **BREAKING: AI enrichment routing moved off `ai:` onto the job_search plugin.** The core `ai:` block keeps `summary` routing and the shared `claude:` / `ollama:` provider-connection blocks; the enrichment `provider` / `model` now live under `plugins.job_search.enrichment` (where enrichment is actually used). `ai.enrichment` is rejected — there is no compat shim. Move the routing (#90):

  ```yaml
  # Before (rejected):
  ai:
    enrichment:
      provider: ollama
      model: qwen2.5:14b

  # After:
  plugins:
    job_search:
      enrichment:
        provider: ollama
        model: qwen2.5:14b
  ```

- **AI timeout warnings now name the provider**: an enrichment timeout logs `<provider> timed out after Ns` (e.g. `ollama timed out after 60s`) instead of a generic message. For ollama, the first timeout in a run also logs a one-time hint that queued requests count against the timeout and to set `OLLAMA_NUM_PARALLEL` (or `ai.ollama.max_parallel: 1`). (#90)

- **`jobs run` now fills the Product column for newly found jobs during the run** (previously only `jobs backfill` filled it). Capped by `max_enrich_companies` (default 50) per run. (#86)

- **Faster CLI startup**: template-rendering dependencies now load only during `init`, not on every command invocation. (#76)

- **LinkedIn and Indeed are fetched separately, each under its own progress row.** When both `linkedin` and `indeed` are enabled, each runs in its own backend fetch with its own progress row, retry, and failure isolation — a slow or failing LinkedIn scrape never blocks or fails the fast Indeed one. The selectors, config keys, progress rows, and `Source` column are all the site names (`linkedin`, `indeed`), never the backend library. An enabled site that returns zero rows across the whole run logs a warning. (#87)

- **BREAKING: `linkedin` and `indeed` are now top-level config sources** (was a single `sources.jobspy:` block with `linkedin` / `indeed` sub-flags and a nested `jobs:` query block). Each site now carries its own `results_wanted_per_query` and `hours_old`; the Indeed-only `country` knob replaces `country_indeed` (and lives only on `indeed`, the one site it affects). `jobs run -S jobspy` is gone — select `-S linkedin` and/or `-S indeed`. There is no compat shim: a config still carrying `sources.jobspy:` fails the normal config-validation check and must be rewritten. Before:

  ```yaml
  sources:
    jobspy:
      enabled: true
      linkedin: true
      indeed: true
      jobs:
        results_wanted_per_query: 50
        hours_old: 168
        country_indeed: USA
  ```

  After:

  ```yaml
  sources:
    linkedin:
      enabled: true
      results_wanted_per_query: 50
      hours_old: 168
    indeed:
      enabled: true
      results_wanted_per_query: 50
      hours_old: 168
      country: USA
  ```
  (#88)
- **Faster `jobs run`**: the Product and Fit/Notes enrichment phases now overlap under one shared concurrency cap (never more than `claude.max_parallel` provider calls in flight across both), detail-page fetches run on a small per-host-throttled pool instead of a single serial loop, the Apple scrape waits on the live search response instead of fixed multi-second sleeps, and the headless scrape pool default rose from 4 to 8 workers so all headless sources run in one wave. (#87)

- **HN "Who's Hiring" now surfaces up to 500 matching posts** (was 100): the default `hn_max_posts` cap was hitting on every run, so the same first 100 relevance-ranked roles recurred and nothing past them was ever scraped. Raised to 500 (the thread fetch already pulls the whole thread).

- **`jobs run` now shows live progress instead of going silent**: in normal mode the run renders a phased live block — a `Scraping sources` group listing every source (each a per-source progress bar, pending -> running -> done), then an `Enriching jobs` group with detail / company-product / fit-and-notes counters — so a long run is visibly alive rather than looking hung. A per-source breakdown (`found / new / already in csv / skipped by location`) and a reconciling `Completed:` line print at the end. The live block renders on any interactive terminal and stays pinned; verbosity controls only how much scrolls above it (normal: warnings only; `-v`: INFO heartbeats and per-source timings; `-vv`: the full stream; `-q`: suppresses the display and every progress line, leaving only errors). Problems surface live above the block as they happen, with a terse end-of-run `Warnings: N (shown above)` line, instead of being held back to a section at the end. During the serial Apple phase the browser runs headless while the block is pinned so its window can't cut into the display. Non-interactive output (cron, launchd, pipes) falls back to plain lines with no ANSI. All human progress now goes to stderr, leaving stdout for the dry-run table and a future `--json`. (#71, #72)

- **`jobs run` live display rebuilt on enlighten** (no behaviour regression, fixes long-run stranding): a 2.5-hour run previously stranded ~700 stale copies of the block in the scrollback because Rich repainted the region on every write and ran a background refresh thread that raced the log stream. enlighten pins the bars in a terminal scroll region and lets the terminal scroll logs above them, with no per-line repaint and no refresh thread. Every source is now its own progress bar that fills as it works and stays pinned at its result (`linkedin  61 found`, red on failure), under a `Scraping sources` header bar with green (ok) / red (failed) segments. The per-row ticking elapsed timer is gone — a known-slow board (LinkedIn, Indeed, the headless Apple scrape) shows a one-time "can take several minutes" note until real progress arrives. An unresponsive terminal now falls back to plain-line mode on entry rather than stalling.

- **Live per-source progress for every board.** Sources used to sit silent during a scrape; now each advances its bar against its own natural unit — search term × country for LinkedIn/Indeed/Apple, boards for Greenhouse, categories for WeWorkRemotely, a single fetch for the rest. One uniform `ctx.report(done, total)` callback drives them all (no per-library log parsing, no extra requests, no background thread).

- **Finished source bars show a coloured outcome breakdown.** When a source completes, its bar re-colours into stacked segments — new (green), already in `jobs.csv` (magenta), skipped by location (yellow), and the duplicate/url-less remainder (grey) — so the result is readable at a glance, not just a count.

- **Generated `.dd-config.yaml` now surfaces every user-configurable setting**: the scaffold exposes the scraper transport knobs (`user_agent`, `timeout`, `search_terms`, `parallel_workers`, `max_pages`), the per-source knobs nested under each source (`wwr_categories`, `greenhouse_boards`, `hn_max_posts`, and the `linkedin` / `indeed` query knobs), and `ai.ollama.max_parallel` — all previously valid config but hidden from the template. `scraper.headless` stays out: it is overridden per scrape phase, so a value set there has no effect. (#71)

- **BREAKING: removed the `plugins.job_search.locations.cities` config field** and the city branch of `location_matches`; filtering is now on `countries` (and `remote`) only. Hard break, no compat shim (pre-1.0 personal tool). (#70)

- **Apple scraper now scopes by Apple's postLocation code** (resolved live via the `jobs.apple.com` refData API), navigating `en-us/search?location=x-<CODE>` so titles return in English for every country; country lookups moved from `sources/_http.py` to a new `scraper/countries.py` module. Removes the old six-country ceiling — Apple now covers any country it posts in. (#70)

### Fixed

- **The interactive Claude launchers now invoke the correctly namespaced slash commands.** `daily-driver day-start`, `day-end`, and `check-in` spawned `claude` with bare slash commands (`/day-start`, `/day-end`, `/check-in`), but the workflow commands install under `.claude/commands/daily-driver/`, so Claude Code namespaces them as `/daily-driver:day-start` (etc.) — the bare names did not resolve. The launchers now send the namespaced form, and the in-workspace command/agent/template docs that cross-reference these commands were updated to match. (#109)

- **RemoteOK now collects infra roles**: the source queried only the unfiltered `/api`, which returns the newest ~100 listings site-wide where SRE/DevOps/Platform roles are sparse — so it routinely matched nothing (0 of 100 in a live check). It now also queries RemoteOK's focused `?tags=devops|kubernetes|aws` views and dedupes across them, surfacing ~20 matching roles in the same live check; `matches_roles` still decides what's kept. (224de38)

- **Enrichment of the earlier sources is no longer lost when an Apple scrape follows.** On a `jobs run` where Apple (or any browser source) runs after the fast sources, the earlier sources' rows are enriched concurrently in the background while Apple scrapes. That background wave was writing its Fit/Notes/Product/Glassdoor results into a throwaway copy of the row list, so they never reached `jobs.csv` even though the run reported them as enriched and spent the LLM budget — leaving those columns blank and forcing a re-run of `jobs backfill`. The wave now writes into the live row list, so its enrichment lands on disk. A Ctrl-C or `SIGTERM` during the overlap now signals that background wave to stop, cancels its pending LLM calls, and joins it (bounded) before the final save, so its in-flight enrichment is kept and counted in `jobs-last-run.json` instead of being abandoned. If the wave can't settle within the bound (a stuck in-flight call), the run logs a warning that the manifest under-reports rather than failing silently. (#107)

- **Several smaller correctness fixes.** A Glassdoor rating is now written when the company's Product cell was already filled (both enrichment fields default on) — previously the rating was fetched and discarded, re-fetched and discarded again on every run and `jobs backfill`, never landing. `jobs prune` no longer corrupts `jobs.archive.csv` when the archive was written by an older release with a different column layout (the 0.2.0 Remote-column upgrade) — it reconciles the headers so archived URLs stay in the dedup set and triaged jobs aren't re-discovered. `jobs status` per-state counts now normalize status spelling the same way the rest of the tool does, so a hand-edited `Ruled_Out` and a canonical `ruled-out` no longer split into two buckets. `gather git --json` (configured search paths but no repos), `jobs run --json --list-sources`, and `jobs run --json` on a non-interrupt crash now all emit valid JSON on stdout instead of empty or plain-text output. (#107)

- **Internal accuracy fixes (no user-visible behavior change in normal runs).** The fit/notes enrichment counter no longer counts a job as enriched when the model returned nothing to write, so the run manifest's `enriched_fit_notes` reflects actual writes. Chatty LLM responses that open with a valid JSON object then add trailing prose now parse instead of being dropped as malformed. URL deduplication strips whitespace at the same boundary the writer and reader use, so a future source emitting padded URLs can't produce duplicate rows. A whitespace-only role coerces to `(unknown)` instead of crashing the row lift. The `jobs prune --status` help text and `docs/commands.md` now show a real status example (`applied`/`interviewing`) rather than the non-existent `active`. The JobSpy live progress bar reaches 100% during the scrape instead of snapping there only at the end. (#107)

- **Disabled enrichment passes no longer render a phase bar**: with both `enrich_product` and `enrich_gd_rating` off (or fit/notes off), the pass's bar previously sat pinned at `0/<all rows>`, reading as a stuck or ignored toggle; a disabled pass now renders no row at all. (#106)

- **Ollama enrichment responses wrapped in markdown fences now parse**: local models routinely fence their JSON (```json ... ```) or preface it with prose despite the strict-JSON prompt; those jobs failed with "non-JSON response" and were left unenriched. The parser now peels the wrapping before parsing; genuinely malformed responses still count as failures. (#103)

- **Fit scoring no longer calls allowed countries a "location mismatch"**: the enrichment prompt now states explicitly that a job located in any configured country is acceptable — previously the bare country list read as candidate metadata and models scored every non-home-country role as a mismatch. (#103)

- **Glassdoor-only company pass is labeled honestly**: with `enrich_product: false` (and `enrich_gd_rating` on), the live phase row now says "Glassdoor ratings" instead of "Company products", so the product toggle no longer looks ignored. (#103)

- **Enrichment budgets are exact and visible**: when wave 1 of an overlapped `jobs run` exhausted `max_enrich_companies` / `max_enrich_fit`, wave 2 could overspend each cap by one call — wave 2 now receives exactly the remaining budget (zero spends nothing). The Company products / Fit and notes progress bars now show the budget-capped call count as their denominator instead of the whole row count, so a capped `jobs backfill` no longer looks like it is ignoring the caps, and the backfill dry-run says when a pass would be capped and that running backfill again continues. (#103)

- **`jobs status` per-state counts are now correct.** The status breakdown read a lowercase `status` column while `jobs.csv` uses the capitalized `Status`, so every row was bucketed as `unknown` and the applied/interviewing/etc. counts (and the awaiting-action total) were always wrong. (#99)

- **LLM scaffolding no longer leaks into the `Product/Purpose` cell.** When the model echoed the prompt's own list/label structure (`Line 1: ...`, a leading `1.`/`1)`/`-`/`*` bullet, or a `Product:`/`Purpose:` label), that prefix was stored verbatim; it is now stripped before the value is written. (#99)

- **A malformed salary in a RemoteOK listing no longer fails the whole source during `jobs run`**: a float or float-string pay value used to raise an error that dropped every RemoteOK result; the value is now coerced tolerantly and the listing is kept (with comp blank if it can't be parsed). (#83)

- **Job fit scores now appear in jobs.csv**: scores were computed by the enricher but silently dropped, leaving the Fit column blank after `jobs run`. Legacy `7/10`-style cells are still readable and normalize to bare integers on the next backfill. (#79)

- **Custom edits to `.claude/hooks` scripts now survive `doctor --fix` and version upgrades**: hook scripts previously were overwritten on every regenerate, bypassing the SHA-256 manifest contract every other managed file follows. They now join that contract — user-edited hooks are preserved (and counted as preserved), and hooks dropped from the package are reaped. Note: the first regenerate after this release refreshes hooks from the package once; edits made after that are preserved. (#78)
- `tracker update --extra` now merges keys into the existing extras instead of replacing them; unmentioned keys are no longer dropped. (#77)
- **Apple jobs no longer dropped by the location filter**: the Apple scraper emitted a bare city (`"Seattle"`) as the job location, which matches no country-name alias, so `location_matches` silently dropped every Apple job when filtering by country (the run funnel collapsed to `new → 0 after location`). Apple's API hands `countryName` in the same record; the scraper now joins city, state/province, and country into `"Seattle, United States of America"`, so the existing country branch matches. Fix is Apple-only — other bare-location sources (greenhouse, HN, remoteok, wwr) genuinely lack a country in their upstream data and are left as a follow-up. (#69)

- **`jobs run` and `jobs backfill` live progress blocks no longer open a large blank gap before the block.** Each block now reserves its full height in a single terminal scroll-region set instead of resizing the region once per progress bar. The old per-bar resizing emitted a separate scroll-region change and bottom-row line feed for every row, which some terminals (iTerm2, VS Code's xterm.js terminal) rendered as a tall run of blank lines before the block. Streamed warning/error lines still appear above the bars and persist in scrollback as before. (A separate frozen-duplicate-block artifact in VS Code's integrated terminal is its DOM renderer, not the program — see the `jobs run` note in `docs/commands.md` for the `terminal.integrated.gpuAcceleration` workaround.) (#101)

## [0.1.0] — 2026-06-01

### Fixed

- **Compensation now recovered for non-US jobs**: JobSpy only regexes salary out of job descriptions for US listings, so Indeed/LinkedIn jobs in Canada (and every other country) landed with a blank `Comp`. `scraper/sources/jobspy.py` now runs the same description extraction for every search country and annualizes hourly/monthly figures so the `Comp` column reads as a comparable yearly amount.

- **generate fallbacks no longer silently corrupt installs or discard user `settings.local.json`**: three bare `except Exception` catches in the generate path were masking real failures. `_render_settings` and `_render_initial_config` now narrow to the expected error types and log the offending path/template at WARNING before falling back. A malformed existing `settings.local.json` is now copied to `settings.local.json.invalid` (and logged) before the rendered defaults replace it, instead of being discarded silently on the next `doctor --fix`.

- **Three concurrency races (P0 correctness)**: (1) `tracker update --note` lost one of two concurrent appends — the note was read and concatenated outside the lock, then clobbered the freshly-loaded entry inside it; the append now happens inside `Tracker.update` under the lock via a new `append_note` argument. (2) `voice-update` locked the data file itself, so `apply_update`'s `os.replace` severed the locked fd from the live inode and broke mutual exclusion between concurrent runs; it now locks a sentinel `voice-profile.md.lock`. (3) `jobs prune` read and classified rows before acquiring `.jobs.lock`, so a concurrent `jobs run` append between the read and the rewrite was silently deleted; the read and classification now run inside the lock.

### Changed

- **Fit scoring now reads `context.md`**: the fit/notes enrichment prompt injects the workspace's `context.md` (when present) into every job evaluation, so fit weighs how well the candidate's real experience matches the role — not just the one-line `persona`. Notes now justify the score and the location fit instead of listing the tech stack; the criteria block is reworded to state the ask explicitly. Without a `context.md`, fit falls back to role/company/location scoring as before. `jobs run` logs a token-cost estimate when `context.md` is large, since it rides every per-job call. The scaffolded `context.md` template gained Experience/Skills and Location-preferences sections to match.

- **Location is the only filter that removes jobs**: `jobs run` surfaces every job matching your configured countries/cities. Compensation is display-only — the scraper writes whatever amount it finds to the `Comp` column and never filters, drops, or flags a job on it.

- **`jobs run` output reconciles the filter funnel**: the location-filter count, enrichment failure/skip counts, a real-run enrichment heads-up, and a one-line `Funnel: N scraped → … → K written` summary are now shown at default verbosity, so jobs no longer vanish between pipeline stages unexplained.

- **Country support is derived from JobSpy's `Country` enum** (~70 countries, was a hand-maintained 6). Any country JobSpy can scrape now works for both the location filter and Indeed search, with no per-country code to add. Bare 2-letter ISO codes are still excluded from location matching to avoid false positives (e.g. "us" matching "Austin").

- **Comp is no longer labeled with a currency**: recovered comp keeps the source's own symbol instead of being re-stamped per search country; the number alongside the location is enough.

### Removed

- **Compensation is now a plain display string**: the typed `Comp` model (with its free-form parser, currency normalization, and period handling), the `plugins.job_search.min_comp_usd` config field, the comp-threshold filter pass, and the `skipped-comp` status are all gone. The scraper still extracts whatever amount it finds and writes it to the `Comp` column verbatim, but comp never filters, drops, or flags a job — location is the only filter that removes jobs. Existing configs that set `min_comp_usd` must remove it (the config model is `extra="forbid"`).

- **Currency filter and FX conversion**: the `plugins.job_search.primary_currency` config field, the currency-mismatch drop, and the `_fx` USD-conversion table are gone. Comp is shown in the listing's own currency and non-matching currencies are no longer dropped (existing configs with `primary_currency` set must remove it — the config model is `extra="forbid"`).

- **Dead code in scraper module**: deleted `scraper/runner.py` `__all__` block (mis-described public surface), removed `scraper/runner.py:_to_int` duplicate (the surviving copy lives in `scraper/comp.py`), and dropped the parallel `SOURCE_REGISTRY` + `_typed_source` wrapper from `scraper/sources/__init__.py` (its lone consumer in `cli/commands/help.py` now enumerates `SCRAPERS` directly). Tautological `tests/test_scraper/test_source_registry.py` removed.

- **Legacy CSV scaffolding**: the on-disk `jobs.csv` legacy-header / `archived`-status migration is gone — the current canonical header is now assumed (a non-canonical `jobs.csv` is used as-is rather than rewritten). Also removed the unused dict-based `append_jobs` writer (the typed `append_jobs_typed` is the only writer) and collapsed the two dry-run table renderers into a single typed one.

- **Legacy launchd label sweep and the dead `plan_summary` daily-state field**: plugins no longer carry `legacy_launchd_labels` (the scheduler only manages current labels); the `daily-state.yaml` `plan_summary` field (never written by the app) is dropped — an existing daily-state file still carrying it will be rejected on read (the model is `extra="forbid"`).

### Added

- **Config-driven criteria scanner for enrichment**: `plugins.job_search.enrichment.criteria` lets users declare extra things to assess in each job description (`{label, assess}` pairs). The scanner rides the existing fit/notes enrichment call — no new LLM requests — extending that prompt's JSON contract with a `criteria` object; meaningful answers fold into the `Notes` column as `Label: value` segments. Quiet by default: empty, whitespace-only, `unknown`, and `n/a` answers (case-insensitive) add nothing, so the common case stays clean. With no criteria configured, the fit/notes prompt is byte-for-byte unchanged. The whole `enrichment` block is now surfaced (commented) in the scaffolded `.dd-config.yaml` with per-knob descriptions, so timeout, cost caps, and which passes run are user-editable.

- **`doctor` check for the Playwright Firefox browser**: when a Playwright source (Apple) is enabled, `doctor` warns on macOS if the browser binary is missing (the pip package installs without it, so the source dies at launch), and `doctor --fix` installs it via a new `integrations/playwright.py` wrapper. Plugin doctor checks can now carry a self-contained `plugin_fixer` callable, run by `_run_plugin_fixers` — so `--fix` repairs plugin findings without core importing plugin code (core's own drift/contract fixes stay dispatched by name via `generate()`).

- **Per-provider enrichment concurrency**: enrichment now fans out for claude as well as ollama. A new `ai.claude.max_parallel` knob (default 4, lower than ollama since claude is rate-limited and runs one CLI subprocess per call) controls claude worker threads; `_ollama_pool_size` is replaced by a provider-agnostic `_enrich_pool_size`. Parallelism raises throughput only — it does not change the `max_enrich_*` budgets or the per-call timeout.

- **`.dd-config.yaml.j2` is codegen'd from `core/config_models.py`**: every Pydantic `Field` now carries `description=` + `json_schema_extra` template metadata; `core/config_template.py` walks `Config` and emits the template. `make config-template` regenerates, `make check-config-template` (wired into `lint`) fails on drift, and a pre-commit hook catches stale templates locally.

- **install-smoke CI**: workspace scaffold step (`init + doctor + tracker add/list`) catches missing package-data regressions; smoke now also runs on direct pushes to `main`.

- **Scraper tests**: dedicated test modules for `weworkremotely` (RSS) and `apple` (Playwright/JSON API) with committed fixtures under `tests/fixtures/scraper/`.

- **`integrations/notify.py`**: `desktop_notify()` wrapper lifts osascript/terminal-notifier subprocess calls out of `scraper/runner.py` into the integrations layer; tests in `tests/test_integrations/test_notify.py`.

- **generate double-check locking test**: `test_concurrent_invocations_only_one_wipe` asserts the flock + re-check-inside-lock pattern prevents duplicate wipes under concurrent invocation.

- **release CI gate**: `tox -e py311,py312` (both interpreters set up explicitly) runs before `python -m build`; post-build wheel install smoke confirms package-data before artifacts attach to the GitHub Release.

- **SHA-pinned GitHub Actions**: all four third-party Actions (`checkout`, `setup-python`, `upload-artifact`, `softprops/action-gh-release`) pinned to 40-char commit SHAs with trailing version comments. Bumped to current latest (major-version jumps across the board). Dependabot `github-actions` ecosystem keeps SHAs current.

- **`make test-quick-parallel`**: exposes the existing `tox -e test-parallel` env (pytest-xdist `-n auto`) for fast inner-loop runs.

### Removed

- **Dead config models deleted** (schema break): `Compensation`, `RoleFilters`, `VoiceProfile`, and `PlaywrightDelays` had zero production readers — config theater with no runtime effect. Their fields (`plugins.job_search.compensation`, `plugins.job_search.role_filters`, `voice_profile`, `scraper.playwright_delays`) are gone, and the matching commented template stanzas were scrubbed. Workspaces carrying any of those blocks now fail validation. Voice persona lives in `voice-profile.md`, not in config.

### Changed

- **BREAKING: `plugins.job_search.scraper` decomposed into three sibling sub-blocks (schema break).** The 25-field `ScraperConfig` god-object is grouped into focused sub-models by concern — `scraper` (transport / retry: `enabled`, `max_retries`, `max_age_days`, `user_agent`, `timeout`, `search_terms`, `headless`, `parallel_workers`, `max_pages`), `enrichment` (`enrich_timeout`, `max_enrich_companies`, `enrich_gd_rating`, `enrich_fit`, `enrich_notes`, `max_enrich_fit`, `detail_delay_seconds`), and `sources` (the source-toggle dict) — with per-source typed toggles (`extra="forbid"` catches knob typos). Per-source knobs that were flat on `scraper` now live on their `SourceToggle` subclass: `wwr_categories` → `weworkremotely`, `greenhouse_boards` → `greenhouse`, `hn_max_posts` → `hn_who_is_hiring` / `hn_jobs`, and the jobspy query knobs (`results_wanted_per_query`/`hours_old`/`country_indeed`, the former `JobsConfig`) → `jobspy.jobs`. All four models are `extra="forbid"`, so a flat `scraper:` block carrying a moved field now fails validation. No compat shim — existing workspace configs must restructure. Before:

  ```yaml
  plugins:
    job_search:
      scraper:
        enabled: true
        enrich_timeout: 45
        max_enrich_companies: 30
        detail_delay_seconds: 0
        wwr_categories: [devops, sysadmin]
        greenhouse_boards: [company-a, company-b]
        hn_max_posts: 50
        sources:
          weworkremotely: true
          greenhouse: true
          hn_jobs: true
          jobspy:
            enabled: true
            results_wanted_per_query: 25
  ```

  After:

  ```yaml
  plugins:
    job_search:
      scraper:
        enabled: true
      enrichment:
        enrich_timeout: 45
        max_enrich_companies: 30
        detail_delay_seconds: 0
      sources:
        weworkremotely:
          enabled: true
          wwr_categories: [devops, sysadmin]
        greenhouse:
          enabled: true
          greenhouse_boards: [company-a, company-b]
        hn_jobs:
          enabled: true
          hn_max_posts: 50
        jobspy:
          enabled: true
          jobs:
            results_wanted_per_query: 25
  ```

- **Job search extracted into a real plugin (`plugins/job_search/`).** The feature's config, CLI, scraper sources, scheduler jobs, and doctor checks now live under `source/daily_driver/plugins/job_search/` and are wired through a static `Plugin` contract (`plugins/_base.py`) listed in `PLUGINS`. Core no longer hardcodes job-search specifics: `core.scheduler`, `core.doctor`, and `core.generate` iterate `PLUGINS` (importing it lazily so core stays import-light), and `PluginsConfig` is assembled from the registry (`extra="forbid"`, matching the strict root). `Plugin.package_data_dirs` adds an extension point so a future plugin can ship slash-commands; `job_search` ships none, but the generate path is exercised by a synthetic-plugin test. Deliberate non-changes for honesty: scraper **source IDs were not namespaced** (qualifying them would break existing workspace configs and CLI args — deferred to a future migration); the **`plugins.job_search` config namespace is unchanged**, so no user migration is needed; and **`integrations/notify.py` stays the generic desktop-notify primitive** (the W11 integrations boundary), not absorbed into the plugin.

- **Logging now uses `core.logging.get_logger` consistently** across the CLI and scraper layers, removing bare `logging.getLogger` and a stray `print(..., file=sys.stderr)` in the tracker. All loggers live under the `daily_driver` namespace so verbosity flags and the Rich handler apply uniformly.

- **CLI startup latency reduced via lazy command/import loading.** The parser no longer imports every subcommand module up front; argv is scanned for the invoked command and only that module's parser is built (other commands get help-only stubs for the top-level listing). `init` defers `core.generate` (Jinja2 + pydantic) and `summary` defers `core.summary` (requests ~47ms), `ai_provider`, and `clipboard` into their consumers. Warm `daily-driver --version` drops from ~240ms to ~180ms wall-clock (~200ms to ~145ms in-process); residual cost is `core.config`/pydantic pulled transitively via workspace resolution.

- **BREAKING: `.dd-config.yaml` root is now strict (`extra="forbid"`).** Unknown top-level keys raise `pydantic.ValidationError` at parse time instead of being silently accepted, so typos like `tracer:` for `tracker:` fail loudly. Pre-existing top-level user keys must move to a documented seam: per-entry data goes under `tracker.extras` (via `daily-driver tracker add --extra key=value`), per-category fields under `tracker.categories.<name>`, and narrative context into `voice-profile.md` (or a sibling `.notes.md` in the workspace).

- **Console stream tests**: rewrote four placeholder tests in `test_console.py` to actually capture stdout/stderr with `capsys` and assert routing; added `test_user_output_is_stdout_not_stderr` regression guard.

- **`scheduler` config is now a typed `SchedulerConfig`** (`checkin.times` list + `jobs.time` string) instead of a freeform `dict[str, Any]`. Unknown scheduler keys — including the legacy `scrape_jobs` — are now rejected at parse time via `extra="forbid"`, replacing the previous runtime "scrape_jobs was renamed" error message.

- **Subprocess calls funnel through `integrations/`.** Git and icalBuddy invocations moved out of `gathers/` into new `integrations/git.py` and `integrations/icalbuddy.py`; `claude_cli` now raises domain exceptions (`ClaudeInvocationError`, `ClaudeTimeoutError`) instead of leaking `subprocess.CalledProcessError` / `TimeoutExpired` to the CLI. Scraper HTTP funnels through `sources/_http.py` (it re-exports `Session` / `HTTPError` / `HTTPTimeout`); `scraper/runner.py` and `scraper/enrichment.py` no longer import `requests` directly.

- **Workspace + output_dir resolution consolidated into `cli/_common.resolve_workspace`.** The discover-or-fail boilerplate copy-pasted across the CLI commands now flows through one helper that raises `WorkspaceError`; the two divergent helpers (`scheduler._resolve_workspace` returning `None`, `_claude_session.resolve_workspace` raising `SessionError`) are removed, and both `_resolve_output_dir` re-implementations (jobs, doctor) now defer to `Workspace.output_dir`.

- **`summary` AI-routing now reads the validated `Config`** instead of a separate `yaml.safe_load` of `.dd-config.yaml`, so config validation is consistent across commands.

- **Top-level CLI errors now show the exception class + cause** without needing `-v`: the non-verbose error path prints `ClassName: message` (and `caused by: ...` one level deep) instead of a bare `str(exc)`, and always logs a full traceback (best-effort) to `<state_dir>/logs/cli-error.log`.

### AI providers

- **Ollama backend for headless tasks** via the `ai:` config block. `enrichment` and `summary` route per-task (`provider: claude | ollama`); each has its own `model` field. Omitting the block preserves claude-only behavior.

- **Parallel ollama enrichment** via `ai.ollama.max_parallel` (default 4). Per-worker log tags (`[enrich w2]`) help trace interleaved failures.

- **`AI providers` doctor row** reports reachability, confirms the configured model is pulled, and shows effective parallelism. Omitted when no task routes to ollama.

- **Interactive launchers stay claude-only** (session resume, agents, workspace `--add-dir` context that ollama does not provide).

### Jobs scraper

- **JobSpy split into per-site scrapers.** `jobspy` now expands to three registry entries — `jobspy_linkedin`, `jobspy_indeed`, `jobspy_google` — so all three sites run concurrently in the Phase 1 parallel pool instead of serially inside one upstream call. Config stays under a single `jobspy:` key, now a nested block with per-site flags (`enabled`, `linkedin`, `indeed`, `google`); the legacy `jobspy: true|false` bool still coerces.

- **Fix: Apple scraper now runs in non-headless mode.** `_non_headless_sources` previously relied on a `type: playwright` config key that `SourceToggle` (`extra="forbid"`) silently rejects, so Apple always fell into the headless phase and crashed on macOS with a Mach port error. Classification now uses the code-level `_PLAYWRIGHT_SOURCES` constant.

- **Playwright browser switched from Chromium to Firefox.** `playwright install firefox` is now required for the Apple scraper. Default `user_agent` updated to a Firefox/128 UA to match. Validated parity: 120 jobs / 115s (Firefox) vs 121 jobs / 114.5s (Chromium).

- **Shared `.jobs.lock`** serializes `jobs run` / `jobs prune` / `jobs run --backfill` mutations on `jobs.csv`.

- **Ctrl-C during `--backfill` flushes partial progress** and names the pre-run `jobs.csv.bak.<unix>` snapshot in the interrupt message. Second Ctrl-C force-quits. CLI exits 130.

- **HN sources hardened**: 429 retry/backoff, Algolia thread discovery, new `hn_jobs` source, age filter. Detail-fetch skipped for HN and Indeed (no useful enrichment).

- **Backfill counters now exclude `status=skipped` rows.** `Backfill complete` reports `+N Notes` (previously hidden). `enrich-fit-notes` logs startup + end-of-pass INFO lines so silent ollama failures are visible.

- **`Jobs backups` doctor row** warns when more than 5 `jobs.csv.bak.*` files accumulate.

- **Backups moved to `<output_dir>/backups/`** with human-readable UTC ISO-8601 stamps (`jobs.csv.bak.YYYY-MM-DDTHH-MM-SS-ffffffZ`, hyphens for Windows filesystem portability). The `Jobs backups` doctor row globs the new location; existing `jobs.csv.bak.<unix>` snapshots in `output_dir/` are left in place for manual cleanup.

- **`jobs run` per-source progress on stdout**: each scraper prints `Now checking <id>...` before starting and a `<id>: N jobs (Xs)` or `<id>: failed (reason)` summary on completion, so the user sees activity before any scraper finishes. Lines are atomic; ordering across the parallel phase is non-deterministic.

- **JobStatus rename**: `archived` → `dropped`. `_migrate_legacy_header` rewrites legacy `Status=archived` rows on next scraper / backfill invocation. Hard break per the MVP no-compat policy.

- **Category-aware tracker statuses**: `category=job` entries warn against statuses outside `{found, skipped, applied, rejected, dropped}`; other categories keep the generic recommended set.

### Logging and output

- **Two-stream Console** (`core.console.Console`): data payloads on stdout, status / warnings / errors / logs on stderr. Module loggers share `Console.get_log_console()` for theme consistency.

- **Repeatable verbosity**: `-v` = INFO, `-vv` = DEBUG, `-q` = errors only. Single `-v` no longer jumps straight to DEBUG.

- **`--no-color` decoupled from markup.** Color is suppressed via `color_system=None`; Rich markup and highlights stay on so tables and styled prefixes still render cleanly.

### CLI

- **W8 polish**: `scheduler {install,uninstall,status}` group replaces the old top-level commands; `materialize` renamed to `generate`; focus/tracker/status improvements; short flags across subcommands; idempotent `init` and `doctor --fix` (restores deleted managed files).

- **`/interview-prep` → `/daily-learning`** slash command rename.

- **W2 breaking rename**: `scrape-jobs` family → `jobs run` / `jobs status` / `jobs prune`.

### Docs

- **Restructured into Diataxis quadrants.** New `docs/README.md` navigation index, new `docs/concepts.md` (mental model + workspace layout), `customization.md` merged into `configuration.md#customization`, developer docs moved to `docs/dev/`.

- **`docs/cli-tree.md`** reframed as orientation-only reference.

- **New `docs/ollama-setup.md`** walkthrough for the Ollama provider.
