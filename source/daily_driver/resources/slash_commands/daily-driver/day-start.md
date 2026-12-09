---
name: day-start
description: Morning planning - gather context and plan the day
---

Morning planning session. Follow these steps in order.

## 0. Capture Current Time

{% if plan_style == "priorities" %}
Record the current time. It tells you which fixed commitments have already passed and which are still ahead:
{% else %}
Record the current time — all time blocks in the plan start from NOW, not the beginning of the day:
{% endif %}

```bash
echo "current_time=$(date +%H:%M) current_date=$(date +%Y-%m-%d) day_of_week=$(date +%A)"
```

{% if plan_style == "priorities" %}
Use `current_time` to drop already-elapsed appointments from the fixed table and to judge what realistically still fits before the next one. Do NOT use it as the start of a schedule — the plan is an ordered priority list, not a time grid. There is no assumed start or end to the working day.
{% else %}
Use `current_time` as the earliest start for any planned work block. Time already past is gone — do not schedule work in time that has already elapsed.
{% endif %}

Also read today's daily-state to detect a late start:

```bash
daily-driver paths daily-state
```

{% if plan_style == "priorities" %}
Read the YAML at that path. If the file is missing or `late_day` is unset, treat it as `false` and continue. If `late_day: true`, shorten the priority list to what is still worth starting and defer the rest to tomorrow. Do not label the day "late" or moralize about the start time — the user sets their own hours. Do NOT block the flow on late_day; it is informational metadata only.
{% else %}
Read the YAML at that path. If the file is missing or `late_day` is unset, treat it as `false` and continue. If `late_day: true`, frame the agenda as a late-day partial plan: prioritize what's still actionable in the remaining hours, defer non-urgent items to tomorrow, and flag the late start at the top of the rendered plan ("Late-day start at HH:MM — partial plan only"). Do NOT block the flow on late_day; it is informational metadata only.
{% endif %}

## 1. Gather Context

Resolve the workspace root, then read `context.md` and `voice-profile.md` from it with the Read tool:

```bash
daily-driver paths root
```

Read `<root>/context.md` and `<root>/voice-profile.md`. If either file is missing, note it and continue — they are optional. Apply the voice patterns for any written communication drafted during or after this session (follow-up emails, messages{% if "job_search" in plugins %}, cover letters, recruiter replies{% endif %}).

## 2. Gather Calendar and Activity

Collect today's calendar events, recent AI sessions, and git activity:

```bash
daily-driver gather calendar
```

```bash
daily-driver gather sessions
```

Each row shows the tool, the time span, the folder, and the session title. Use them to see what was worked on since yesterday.

```bash
daily-driver gather git
```

## 3. Review Carry-forward

Find the latest notes file from before today:

```bash
daily-driver paths daily-notes --previous
```

Read the file at the printed path with the Read tool. If no path is printed, there is no carry-forward — proceed.

The file may be several days old. Tell the user its date (from the file name), and check each item against the tracker (step 4) before you carry it forward: leave out or update what has been finished or changed since.

Extract structured carry-forward items from the notes file. Items labeled `BLOCKED`, `STALE`, or `CARRY-OVER` should be surfaced:

- **BLOCKED**: confirm the blocker still applies. If resolved, remove the blocked flag.
- **STALE** (3+ days): raise directly — "This has been carried N days. Is it still active? Options: schedule it concretely today, defer with a target date, or drop it." Do not silently add it to the plan.
- **CARRY-OVER**: add to the proposed plan in natural priority position. Do not treat them as lower priority than new items just because they carried over.

## 4. Review Tracker

Check the tracker for follow-ups due and active entries:

```bash
daily-driver tracker follow-ups --overdue
```

```bash
daily-driver tracker list
```

## 5. Check Status Dashboard

Get an overview of the workspace state:

```bash
daily-driver status
```

## 6. Personal Tasks

Pre-populate personal items as `plan_items` with `type: personal` from three sources:

1. **Recurring** — items listed under "Recurring Tasks" in context.md (read in step 1). Add each as a plan_item with `type: personal`, `recurring: true`, `time_block: null`. Always present; do not ask about these.
2. **Carried over** — carry_forward items from step 3 with `type: personal`. Include all of them; preserve their text and carry_forward_id.
3. **Ad-hoc** — ask the user: "Anything extra today beyond [list the recurring items]? Include anything time-bound (doctor, errands, walks)."

For each ad-hoc item, extract:

- `text`: description
{% if plan_style == "priorities" %}
- `time_block`: "HH:MM-HH:MM" only for a real appointment the user named a time for; `null` for everything else
- `recurring: false`

If the user gives a time for an appointment but no duration, ask: "How long for that?" (needed for calendar sync). Never ask how long an open-ended task will take.
{% else %}
- `time_block`: "HH:MM-HH:MM" if time-bound, null if open-ended
- `recurring: false`

If the user mentions a time but no duration, ask: "How long for that?" (needed for calendar sync).
{% endif %}

If no extra tasks, proceed.

## 7. Plan the Day

Using the work-planner agent behavior, present:

{% if plan_style == "priorities" %}
1. **Fixed** — Only externally-imposed commitments (appointments, meetings, calls, travel), with the clock time they actually carry. Nothing else gets a time.
{% else %}
1. **Today's Schedule** — Meetings and fixed commitments with time blocks
{% endif %}
2. **Tracker** — Follow-ups due and active entries that need attention today{% if "job_search" in plugins %}; for `job` entries, active applications by stage and new leads to research{% endif +%}
3. **Carry-forward** — Structured items from step 3 (BLOCKED, STALE, CARRY-OVER) — includes both work and personal items
{% if plan_style == "priorities" %}
4. **Priorities** — An ordered table of what to do, work and personal together, ranked by real constraints (deadlines, dependencies, what must land before a fixed commitment or a trip). No times, no durations, no buffer arithmetic. All items are plan_items.

Use the ordered-table format:

```
| # | Item | Why here |
|---|---|---|
| 1 | `task-012` - Migration - Cut over read replicas | Blocks the Thursday freeze |
```

Reference tracker entries by their `{category}-NNN` ID (e.g. `task-012`, `errand-005`). For items not tied to a tracker entry, omit the ID and prefix with `Personal:`.

Keep the list short enough to be a real plan. If four stale items are all technically outstanding, do not rank all four — surface them as a decision instead.
{% else %}
4. **Proposed Plan** — Time-blocked plan starting from `current_time` (step 0), accounting for meetings, personal items, and buffer. Do not schedule work in time that has already passed. All items (work and personal) are plan_items.

Use the required time block format: `- HH:MM - HH:MM | <tracker-id> - <label> - Task description` where `<tracker-id>` is the `{category}-NNN` ID from the tracker (e.g. `task-012`, `errand-005`). For items not tied to a tracker entry (personal, ad-hoc), omit the tracker-id segment.
{% endif %}

Then ask the user:

- Does this look right?
- Anything to add or reprioritize?
- Any known interrupts or blockers today?

## 8. Save Plan

`daily-driver day-start` has already written a plan stub at the canonical path
and recorded the day's state in `<workspace>/.daily-driver/state/daily/<date>.yaml`
— do NOT mint a new file. Resolve the canonical path and overwrite the stub
with the finalized plan:

```bash
daily-driver paths daily-plan
```

Write the plan to that path with YAML frontmatter followed by the markdown body. The frontmatter must include:

- `date`: today's date
- `generated_at`: current time HH:MM
- `carry_forward`: items from step 3 (`carried_days` already incremented — copy values as-is). Includes both work and personal items.
{% if plan_style == "priorities" %}
- `plan_items`: one entry per planned item (work and personal), **in priority order** — list position is the ranking. Each carries `time_block` (`null` for everything except externally-imposed appointments), `tracker_id` (the `{category}-NNN` ID, or `null` for items not tied to a tracker entry), `type`, `status: planned`, `carry_forward_id` linking to source cf-NNN where applicable, and for personal items: `recurring`
{% else %}
- `plan_items`: one entry per planned item (work and personal) with `time_block`, `tracker_id` (the `{category}-NNN` ID, or `null` for items not tied to a tracker entry), `type`, `status: planned`, `carry_forward_id` linking to source cf-NNN where applicable, and for personal items: `recurring`
{% endif %}

See the work-planner agent's "Plan File Frontmatter" section for the exact schema.

## 9. Sync Plan to Calendar

{% if plan_style == "priorities" %}
Once the plan file is written, push any real appointments to the local macOS Calendar:
{% else %}
Once the plan file is written, push its time blocks to the local macOS Calendar:
{% endif %}

```bash
daily-driver calendar sync
```

{% if plan_style == "priorities" %}
This is best-effort and macOS-only: it writes each `plan_items` entry that has a `time_block` ("HH:MM-HH:MM") as a calendar event, replacing any it wrote earlier today (idempotent). Since the plan is an ordered list rather than a schedule, most days have few or no such entries — a "no time blocks" warning is the normal case, not a failure. If it prints any warning (sync disabled, no time blocks, or a permission issue), note it and proceed — never block the session on calendar sync.
{% else %}
This is best-effort and macOS-only: it writes each `plan_items` entry that has a `time_block` ("HH:MM-HH:MM") as a calendar event, replacing any it wrote earlier today (idempotent). If it prints a warning (sync disabled, no time blocks, or a permission issue), note it and proceed — never block the session on calendar sync.
{% endif %}
