"""The per-run durable-record sink: append, rescan, upgrade, flush.

:class:`_JobSink` owns one run's growing rows list and dedup state, appending
each source's rows to jobs.csv as it lands and rewriting the file in place as
enrichment fills cells. Built and driven by :func:`runner._run_impl` and
:func:`runner.run_backfill`.
"""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from daily_driver.core.clock import today
from daily_driver.core.locking import file_lock
from daily_driver.core.logging import get_logger
from daily_driver.core.statuses import normalize_status
from daily_driver.plugins.job_search.config import JobSearchPlugin
from daily_driver.plugins.job_search.jobs_lock import workspace_busy_notice
from daily_driver.plugins.job_search.scraper.closure import closed_cells
from daily_driver.plugins.job_search.scraper.models import (
    ENRICH_ELIGIBLE_STATUSES,
    comp_is_fillable,
    split_source,
)
from daily_driver.plugins.job_search.scraper.rows import (
    _better_sighting,
    _board_upgrade_target,
    _csv_row_identity,
    _enriched_from_scraped,
    dedup_key,
    location_matches,
)

if TYPE_CHECKING:
    from daily_driver.plugins.job_search.scraper.models import EnrichedJob

log = get_logger(__name__)


@dataclass
class _TrackedRow:
    """What the program last knew about one jobs.csv row.

    Two baselines because the model normalizes what it reads (``7/10`` -> ``7``,
    a blank Date Verified is filled): ``held`` answers "did the program change
    this cell?", ``seen`` answers "did the user?".
    """

    seen: dict[str, str]  # file text as last read or written by the program
    held: dict[str, str] = field(default_factory=dict)  # model cells at that time
    jobs: list[EnrichedJob] | None = None  # list holding the live model, if any
    index: int = 0
    upgraded: bool = False  # counted once, even if its save is retried
    reported_missing: bool = False


def _cell_text(row: dict[str, str]) -> dict[str, str]:
    # DictReader yields None cells for short rows and a None key for long ones.
    return {column: value or "" for column, value in row.items() if column is not None}


def _row_key(row: dict[str, str]) -> tuple[str, str, str]:
    # A Link can be shared by several rows; Company and Role tell them apart.
    return (
        _csv_row_identity(row),
        (row.get("Company") or "").strip(),
        (row.get("Role") or "").strip(),
    )


def _record_unedited(on_disk: dict[str, str], seen: dict[str, str]) -> bool:
    # A board upgrade replaces Source and Link together, so an edit to either
    # blocks both.
    return all(
        (on_disk.get(column) or "") == seen.get(column, "")
        for column in ("Source", "Link")
    )


def _merge_cells(
    row: dict[str, str],
    changes: dict[str, str],
    on_disk: dict[str, str],
    seen: dict[str, str] | None,
) -> None:
    """Apply the program's ``changes`` to ``row``, except where the user edited.

    ``seen`` is None for a row the program has never tracked.
    """
    for column, value in changes.items():
        if seen is None or (on_disk.get(column) or "") == seen.get(column, ""):
            row[column] = value


class _JobSink:
    """The durable-record checkpoint for one run: appends each source's rows to
    jobs.csv as it lands, then lets enrichment update those rows in place with
    periodic flushes.

    The sink is the single owner of the run's growing ``rows`` list and the
    dedup state. ``append_source`` dedups one source's scraped dicts (against the
    known url/key sets PLUS rows appended earlier this run), drops url-less rows,
    location-filters, lifts survivors to ``EnrichedJob``, appends them to
    jobs.csv under the sentinel lock, and folds them into ``rows`` so a later
    source (the Apple wave) dedups against them. ``flush`` merges the cells the
    program changed into the file as it is now, so a mid-enrichment crash loses
    at most one flush window and hand edits survive. ``_rows_lock`` serializes
    appends against flushes across threads; the sentinel lock is held only
    around each I/O burst, never across LLM calls.
    """

    def __init__(
        self,
        *,
        csv_path: Path,
        lock_path: Path,
        header: list[str],
        known_urls: set[str],
        known_keys: set[str],
        plugin: JobSearchPlugin,
        external_lock_held: bool = False,
        preexisting_rows: list[dict[str, str]] | None = None,
        descriptions: dict[str, str] | None = None,
    ) -> None:
        self.csv_path = csv_path
        self.lock_path = lock_path
        self.header = header
        # Sidecar description store (url -> text), loaded once by the caller.
        # Folded into by append_source, persisted by flush -- see the
        # descriptions module docstring for why this lives outside jobs.csv.
        self._descriptions = descriptions or {}
        self._descriptions_dirty = False
        # backfill holds the sentinel ``file_lock`` for its whole lifecycle (read
        # -> enrich -> rewrite) so no other command writes the file meanwhile.
        # flock is not reentrant across fds in one process, so the sink must NOT
        # re-take it per flush in that
        # mode -- it would deadlock against the lock the caller already holds.
        self._external_lock_held = external_lock_held
        # Dedup state: seeded from jobs.csv + the archive table, then GROWN as
        # rows are appended this run. A hit means the row is already on disk (or
        # was just written by an earlier source) -> "known". The Apple wave
        # dedups against phase-1's appended rows through this same set, so a
        # cross-source duplicate is phase-1-wins and counts as known (deliberate;
        # the row genuinely is in the csv by then). Intra-source exact duplicates
        # (one source's list repeating a row) are caught per-call and counted as
        # the funnel's "other", matching the old _per_source_funnel.
        self._known_urls = known_urls
        self._known_keys = known_keys
        self._plugin = plugin
        # jobs.csv as the run found it, as raw CSV dicts. Drives backlog
        # selection, closure and the re-sighting summary; flush writes from the
        # file as it is now, never from this. Backfill leaves it empty and
        # registers its rows through ``load_stored``.
        self.preexisting_rows: list[dict[str, str]] = list(preexisting_rows or [])
        # The first len(preexisting_rows) entries stay aligned with it (``fold``).
        self._tracked: list[_TrackedRow] = [
            _TrackedRow(seen=_cell_text(row)) for row in self.preexisting_rows
        ]
        # Rows this run re-saw in a scrape (the deduped "known" branch): identity
        # (_csv_row_identity-compatible -- stripped URL, else (company, role) key)
        # -> the scraped job dict. Every ``flush`` applies it through
        # ``_apply_rescan_updates`` to refresh Date Verified and heal a missing
        # description on the stored row. Empty for backfill (it never scrapes).
        self._reseen: dict[str, dict[str, Any]] = {}
        # URLs that already carried a non-empty sidecar description at run start.
        # ``rescan_summary`` uses this to count how many re-sightings actually
        # HEAL a gap (fill-only) independently of when the persisting flush runs,
        # so the scrape-phase summary is accurate even before the final flush and
        # on --no-enrich runs.
        self._original_desc_urls: set[str] = {
            url for url, text in self._descriptions.items() if (text or "").strip()
        }
        # Master list every enricher mutates in place; also a flush source.
        self.rows: list[EnrichedJob] = []
        # Never-enriched backlog rows this run re-enriches in place (see
        # ``fold``). Kept off ``rows`` so they don't count as new jobs.
        self.folded_rows: list[EnrichedJob] = []
        # Optional one-shot hook fired inside ``flush`` immediately before the
        # first ``atomic_write_rows``. backfill uses it to take the pre-mutation
        # backup LAZILY -- only when a write actually happens -- so a no-op
        # backfill (e.g. server down, nothing to persist) neither backs up nor
        # rewrites the file. ``_pre_write_done`` makes it fire exactly once.
        self.pre_write_hook: Callable[[], None] | None = None
        self._pre_write_done = False
        # When set (backfill), ``flush`` SKIPS the write -- and so the lazy
        # backup -- when the file already holds the merged rows, so a
        # server-down / nothing-changed backfill leaves no churn. The run path
        # leaves this False.
        self.skip_flush_if_unchanged = False
        # Serializes every disk-mutating section against every other one. An
        # append (extend rows + write the rows to disk) and a flush (snapshot +
        # rewrite the whole file) must each be atomic relative to the other:
        # during scrape/enrich overlap the Apple wave appends on the coordinator
        # thread while the wave-1 enrichment thread flushes. Held for the whole
        # critical section, NOT just the in-memory step -- a flush interleaving
        # between an append's list-extend and its file-write would otherwise
        # duplicate or drop rows on disk. Order is always this lock then the
        # cross-process ``file_lock``, everywhere. Slot replacement
        # (out[i] = job) inside an enricher is GIL-atomic and only ever touches
        # an index that wave already owns, so it needs no lock.
        self._rows_lock = threading.Lock()
        # Per-source funnel accumulated at append time (mirrors _per_source_funnel).
        self.funnel: dict[str, dict[str, int]] = {}
        # Run totals for the reconciling Completed line.
        self.raw_found = 0
        # URLs of previously VERIFICATION-CLOSED archived rows (url -> closed
        # date). A re-discovered watch URL is a reopened job: appended normally
        # but announced loudly, never silently slipped back in.
        self.reopen_watch: dict[str, str] = {}
        self.reopened = 0
        # Aggregator rows rewritten to their board twin's record this run
        # (see _maybe_upgrade_source / _apply_run_row_upgrades). Surfaced in
        # the run summary and manifest -- a Source/Link rewrite on the durable
        # record must never be invisible to the user auditing jobs.csv.
        self.upgraded = 0
        # Board-diff closures not yet saved: row URL -> the cells decided from
        # the run-start row. Flush rechecks each against the current row, drops
        # the ones no longer closable, and moves the saved ones to closed_links.
        self.closures: dict[str, dict[str, str]] = {}
        self.closed_links: set[str] = set()
        self.pre_filter = 0  # new (deduped, url-bearing, pre-location) survivors
        self.loc_filtered = 0
        # Sticky: a periodic flush hit an OSError and the rows it would have
        # persisted live only in memory. Enrichment keeps going (the in-memory
        # state is intact and the final flush retries), but run() warns at the
        # end so a silent disk problem can't masquerade as a healthy run.
        self.persistence_degraded = False
        self._degraded_reason = ""

    def _disk_lock(self) -> AbstractContextManager[None]:
        """The cross-process lock to take around a disk-mutating section.

        When the caller already holds the sentinel ``file_lock`` for the whole
        lifecycle (backfill), this is a no-op so the inner section does not
        re-acquire a non-reentrant flock and deadlock. Otherwise (run) it is the
        real per-section ``file_lock``.
        """
        if self._external_lock_held:
            return nullcontext()
        # Notice-only (no timeout): a mid-run flush must never abort a healthy
        # run on a slow peer. The non-blocking-first acquire keeps the notice
        # silent unless a flush genuinely contends with another command.
        return file_lock(self.lock_path, on_contention=workspace_busy_notice)

    def _require_file(self) -> None:
        """Raise when jobs.csv vanished: writing would replace it with a subset."""
        if self._tracked and not self.csv_path.exists():
            raise FileNotFoundError(f"{self.csv_path} is missing")

    def append_source(
        self, source_id: str, jobs: list[dict[str, Any]]
    ) -> dict[str, int]:
        """Dedup/filter/lift one source's rows, append them, return its funnel.

        Returns the per-source counts (found/new/known/loc_skip). The dedup-set
        growth, the funnel/totals, and the master ``rows`` list are committed
        ONLY after the file append succeeds, so the in-memory state never claims
        rows that aren't on disk (no phantom dedup entries). A file-write failure
        leaves all state untouched and raises ``ScraperError`` for the caller to
        isolate as a failed source.

        Safe to call repeatedly for the SAME ``source_id``: the funnel/totals
        accumulate (``setdefault`` + ``+=``) and the dedup sets grow, so the slow
        jobspy-backed sources checkpoint each finished (term x country) unit
        and the board sources each finished board by calling this per unit. Later units dedup against earlier ones through the
        grown ``_known_urls`` / ``_known_keys``, so an intra-source duplicate
        spanning units is counted "known", never double-appended.

        Thread-safe for concurrent callers: the WHOLE body (dedup-set reads,
        classification, the file write, and every commit) runs under
        ``_rows_lock``, so a jobspy worker thread checkpointing a unit and the
        coordinator appending another source serialize cleanly. The disk lock is
        taken inside, around the write only (lock order is always _rows_lock then
        file_lock, matching :meth:`flush`).
        """
        from daily_driver.plugins.job_search.scraper.context import ScraperError
        from daily_driver.plugins.job_search.scraper.csv_io import (
            append_jobs_typed,
            read_header,
        )

        with self._rows_lock:
            counts = self.funnel.setdefault(
                source_id, {"found": 0, "new": 0, "known": 0, "loc_skip": 0}
            )
            # Classify the source's rows into a deferred-commit plan WITHOUT
            # mutating any shared state yet. ``found`` is the only counter touched
            # here (the raw scrape tally; it survives a write failure); every
            # classified count and dedup-set growth is applied below, after the
            # write lands.
            counts["found"] += len(jobs)
            self.raw_found += len(jobs)
            # Intra-source dedup: a single source's list may repeat a row (e.g.
            # Apple's locale loop). Those are the funnel's "other" -- found but not
            # classified -- so detect them here without counting them as "known".
            seen_urls: set[str] = set()
            seen_keys: set[str] = set()
            to_append: list[EnrichedJob] = []
            commit_urls: list[str] = []
            commit_keys: list[str] = []
            known = 0
            loc_skip = 0
            new = 0
            for job in jobs:
                # Strip the url at the dedup boundary so the in-memory known-set
                # key matches the stripped value RawScrapedJob writes to disk and
                # load_existing_jobs seeds back -- otherwise a padded url dedups
                # unstripped here but stripped on disk, re-appearing as a dup.
                url = (job.get("url") or "").strip()
                key = dedup_key(job.get("company", ""), job.get("role", ""))
                if (url and url in seen_urls) or (key and key in seen_keys):
                    continue  # within-call duplicate -> "other"
                if url:
                    seen_urls.add(url)
                if key:
                    seen_keys.add(key)
                if (url and url in self._known_urls) or (
                    key and key in self._known_keys
                ):
                    known += 1
                    # Record the re-sighting so ``_apply_rescan_updates`` can act
                    # on the carried row at flush -- under BOTH identities: a
                    # cross-source twin matches by company+role key while the
                    # stored row's identity is its own (different) Link, so the
                    # key entry is the only handle that row can find it by.
                    for identity in (url, key):
                        if identity and _better_sighting(
                            self._reseen.get(identity), job
                        ):
                            self._reseen[identity] = job
                    continue
                if not url:
                    # url-less new jobs cannot be deduped on future runs; drop them.
                    log.warning(
                        "Dropping job with no URL (cannot dedup on future runs): %s",
                        job.get("company", ""),
                    )
                    continue
                if not location_matches(job, self._plugin):
                    loc_skip += 1
                    continue
                new += 1
                commit_urls.append(url)
                if key:
                    commit_keys.append(key)
                to_append.append(_enriched_from_scraped(job))

            # A watch-listed URL belongs to a job that verification once
            # closed: announce the reopen loudly (it still appends below).
            for enriched_job in to_append:
                closed_on = self.reopen_watch.get(enriched_job.url)
                if closed_on is not None:
                    self.reopened += 1
                    log.warning(
                        "Reopened (previously closed %s): %s -- %s %s",
                        closed_on or "unknown date",
                        enriched_job.company,
                        enriched_job.role,
                        enriched_job.url,
                    )

            # Fold any scrape-time descriptions (e.g. JobSpy's LinkedIn body)
            # into the sidecar store so flush persists them alongside the row.
            for enriched_job in to_append:
                if (
                    enriched_job.url
                    and enriched_job.description_text
                    and self._descriptions.get(enriched_job.url)
                    != enriched_job.description_text
                ):
                    self._descriptions[enriched_job.url] = enriched_job.description_text
                    self._descriptions_dirty = True

            if to_append:
                # Write to disk first, then commit the in-memory state, all under
                # the held _rows_lock so a concurrent flush can't interleave
                # between extend and write (which would duplicate/drop rows on
                # disk). append_jobs_typed raises ScraperError on an OSError, which
                # propagates here BEFORE the rows.extend and the dedup/funnel
                # commit below -- so a write failure rolls back to nothing
                # committed and the caller isolates the source.
                with self._disk_lock():
                    try:
                        self._require_file()
                        # The user may have reordered or added columns mid-run.
                        header = read_header(self.csv_path) or self.header
                        self._require_link_column(header)
                    except OSError as exc:
                        raise ScraperError(
                            f"Cannot read {self.csv_path}: {exc}"
                        ) from exc
                    append_jobs_typed(self.csv_path, to_append, header)
                for enriched_job in to_append:
                    csv_row = enriched_job.to_csv_row()
                    written = {column: csv_row.get(column, "") for column in header}
                    self._tracked.append(
                        _TrackedRow(
                            seen=written,
                            held=dict(written),
                            jobs=self.rows,
                            index=len(self.rows),
                        )
                    )
                    self.rows.append(enriched_job)
            # Commit dedup state + funnel/totals only now that the rows are durable.
            self._known_urls.update(commit_urls)
            self._known_keys.update(commit_keys)
            counts["known"] += known
            counts["loc_skip"] += loc_skip
            counts["new"] += new
            self.loc_filtered += loc_skip
            self.pre_filter += new
            return dict(counts)

    def load_stored(
        self, jobs: list[EnrichedJob], stored_rows: list[dict[str, str]]
    ) -> None:
        """Adopt the whole file as ``rows`` (backfill), one job per stored row.

        Call before enrichment mutates ``jobs``.
        """
        self.rows = jobs
        for index, (job, stored) in enumerate(zip(jobs, stored_rows)):
            held = job.to_csv_row()
            # Backfill canonicalizes Status spelling, so measure it against the
            # stored text rather than the already-normalized model.
            held["Status"] = stored.get("Status") or ""
            self._tracked.append(
                _TrackedRow(
                    seen=_cell_text(stored), held=held, jobs=self.rows, index=index
                )
            )

    def fold(self, jobs: list[EnrichedJob], positions: list[int]) -> None:
        """Track backlog jobs, each lifted from ``preexisting_rows[position]``.

        Call before enrichment mutates ``jobs``, and pass THE SAME list the
        wave mutates by slot replacement, so periodic flushes see its results.
        """
        self.folded_rows = jobs
        for index, (job, position) in enumerate(zip(jobs, positions)):
            tracked = self._tracked[position]
            tracked.jobs, tracked.index, tracked.held = jobs, index, job.to_csv_row()

    def _match_tracked(
        self, disk_rows: list[dict[str, str]]
    ) -> list[_TrackedRow | None]:
        """Pair each on-disk row with what the program knows about it.

        Rows match on Link, Company and Role, however the file is sorted; among
        several such rows, the one with the most unchanged cells wins. A tracked
        row the user deleted pairs with nothing, so it is never written back.
        """
        by_key: dict[tuple[str, str, str], list[_TrackedRow]] = {}
        for tracked in self._tracked:
            by_key.setdefault(_row_key(tracked.seen), []).append(tracked)
        matches: list[_TrackedRow | None] = []
        for row in disk_rows:
            candidates = by_key.get(_row_key(row))
            if not candidates:
                matches.append(None)
                continue
            best = max(
                range(len(candidates)),
                key=lambda position: sum(
                    value == (row.get(column) or "")
                    for column, value in candidates[position].seen.items()
                ),
            )
            matches.append(candidates.pop(best))
        # A renamed Company or Role still matches when its Link is unambiguous.
        tracked_counts = Counter(
            _csv_row_identity(tracked.seen) for tracked in self._tracked
        )
        disk_counts = Counter(_csv_row_identity(row) for row in disk_rows)
        unmatched = {
            identity: tracked
            for candidates in by_key.values()
            for tracked in candidates
            if tracked_counts[identity := _csv_row_identity(tracked.seen)] == 1
        }
        for position, row in enumerate(disk_rows):
            identity = _csv_row_identity(row)
            if matches[position] is None and disk_counts[identity] == 1:
                matches[position] = unmatched.get(identity)
        return matches

    def _apply_rescan_updates(
        self,
        row: dict[str, str],
        on_disk: dict[str, str],
        tracked: _TrackedRow | None,
    ) -> None:
        """Apply updates to a row we re-saw this run (deduped 'known' rows).

        The single seam for on-rescan behavior -- add/remove actions here.
        Backfill never scrapes, so ``_reseen`` is empty and this is a no-op.
        """
        job = self._reseen_for(on_disk) if self._reseen else None
        if job is None:
            return
        seen = None if tracked is None else tracked.seen
        proposed = dict(row)
        # An untracked row may be one whose Link the user just changed.
        if tracked is not None and _record_unedited(on_disk, tracked.seen):
            if self._maybe_upgrade_source(proposed, job) and not tracked.upgraded:
                tracked.upgraded = True
                self.upgraded += 1
        # Freshness: a re-sighting is affirmative liveness evidence (drives
        # stale detection / prune).
        proposed["Date Verified"] = today().isoformat()
        changes = {
            column: value
            for column, value in proposed.items()
            if value != row.get(column)
        }
        previous_verified = row.get("Date Verified")
        _merge_cells(row, changes, on_disk, seen)
        # Log only on an actual change so periodic + final flushes don't repeat
        # the line for the same row.
        if row.get("Date Verified") != previous_verified:
            log.info(
                "Re-seen, Date Verified -> %s: %s",
                row["Date Verified"],
                _csv_row_identity(row),
            )
        # Heal a missing sidecar description (Indeed etc. carry it only at
        # scrape; the detail enricher is bot-walled). Fill-only; never
        # overwrite an existing entry (a re-scrape may be truncated). Filed
        # under the URL the row ends up with after any upgrade.
        url = (row.get("Link") or "").strip()
        if url:
            desc = (job.get("description_text") or "").strip()
            if desc and not self._descriptions.get(url, "").strip():
                self._descriptions[url] = desc
                self._descriptions_dirty = True
                log.info("Healed missing description (%d chars): %s", len(desc), url)

    def _reseen_for(self, row: dict[str, str]) -> dict[str, Any] | None:
        """This run's best re-sighting for a stored row: Link slot vs key slot.

        A cross-source twin was classified known via the company+role key but
        carries its own URL, so the stored row's Link never appears in the
        collector -- the key entry is the only handle. When BOTH slots hit
        (the row's own source re-saw it AND a twin arrived), the same
        preference that fills the slots picks between them, so a board
        sighting is never shadowed by a same-URL aggregator one.
        """
        url_job = self._reseen.get(_csv_row_identity(row))
        key = dedup_key(row.get("Company") or "", row.get("Role") or "")
        key_job = self._reseen.get(key) if key else None
        if url_job is None:
            return key_job
        if (
            key_job is not None
            and key_job is not url_job
            and _better_sighting(url_job, key_job)
        ):
            return key_job
        return url_job

    def _maybe_upgrade_source(self, row: dict[str, str], job: dict[str, Any]) -> bool:
        """Upgrade an aggregator row in place to the board record that re-sighted it.

        Board sources enumerate a company's complete listing: their hosted URL
        is stable and board-diff closure can verify it, while an aggregator
        Link (LinkedIn especially) rots behind a signup wall and verifies
        nothing. First-arrival-wins dedup means the aggregator row is already
        on disk when the board twin lands -- so preference is applied here, at
        flush, by rewriting Source/Link on the stored row. Untriaged rows only
        (the record behind a user's application never changes under them);
        board-to-board collisions keep first-wins; there is no downgrade path.
        """
        target = _board_upgrade_target(row.get("Source") or "", job)
        if target is None:
            return False
        if normalize_status(row.get("Status") or "") not in ENRICH_ELIGIBLE_STATUSES:
            return False
        new_source, new_url = target
        log.info(
            "Upgraded to board record: %s -- %s (%s %s -> %s %s)",
            row.get("Company", ""),
            row.get("Role", ""),
            row.get("Source", ""),
            row.get("Link", ""),
            new_source,
            new_url,
        )
        row["Source"] = new_source
        row["Link"] = new_url
        # Fill-only comp: the board record may carry scrape-time pay
        # (greenhouse/lever) the aggregator row never had.
        if comp_is_fillable(row.get("Comp") or "") and (job.get("comp") or "").strip():
            row["Comp"] = job["comp"]
        return True

    def _apply_run_row_upgrades(self, upgradable: set[int]) -> None:
        """Apply the board-record upgrade to rows appended THIS run.

        ``_apply_rescan_updates`` handles only rows from before the run; a fast
        aggregator source's row appended earlier this same run collides the
        same way when the slow board walk reaches its twin, so its model is
        upgraded here. ``upgradable`` holds the ``rows`` indices still untriaged
        in the file. Caller holds _rows_lock.
        """
        if not self._reseen:
            return
        for i, enriched in enumerate(self.rows):
            if i not in upgradable:
                continue
            key = dedup_key(enriched.company, enriched.role)
            job = self._reseen.get(key) if key else None
            if job is None:
                continue
            target = _board_upgrade_target(enriched.source, job)
            if target is None:
                continue
            new_source, new_url = target
            canonical, board = split_source(new_source)
            updates: dict[str, Any] = {
                "source": new_source,
                "url": new_url,
                "source_canonical": canonical,
                "source_board": board,
            }
            if comp_is_fillable(enriched.comp) and (job.get("comp") or "").strip():
                updates["comp"] = job["comp"]
            if not enriched.description_text.strip():
                desc = (job.get("description_text") or "").strip()
                if desc:
                    updates["description_text"] = desc
            log.info(
                "Upgraded to board record: %s -- %s (%s %s -> %s %s)",
                enriched.company,
                enriched.role,
                enriched.source,
                enriched.url,
                new_source,
                new_url,
            )
            self.rows[i] = enriched.model_copy(update=updates)
            self.upgraded += 1

    def _apply_closure(self, row: dict[str, str]) -> str | None:
        """Close ``row`` if a pending closure still applies; return its URL.

        Judged and annotated from the current row, so a status or note the user
        set since the run started is respected.
        """
        url = (row.get("Link") or "").strip()
        decided = self.closures.get(url)
        if decided is None:
            return None
        cells = closed_cells(row, decided["Date Closed"])
        if cells is None:
            log.warning(
                "Board-diff: not closing %s; its status is now %r",
                url,
                row.get("Status") or "",
            )
            return None
        row.update(cells)
        return url

    def set_closures(self, closures: dict[str, dict[str, str]]) -> None:
        # Locked: a flush on the overlap thread reassigns ``closures`` when done.
        with self._rows_lock:
            self.closures = closures

    def has_resightings(self) -> bool:
        """True when this run re-saw a known row.

        A --no-enrich run makes no final rewrite, so it must flush explicitly to
        persist the refreshed Date Verified / healed description this signals.
        """
        return bool(self._reseen)

    def rescan_summary(self) -> tuple[int, int, int]:
        """Freshness split for the scraping summary, independent of flush timing.

        Returns ``(still_visible, not_seen, healed)``: pre-existing rows the
        scrape re-confirmed live, pre-existing rows it did not re-return, and
        re-sightings that fill a previously-empty sidecar description. Derived
        from the re-sighting collector and the run-start pre-existing rows, so it
        is accurate before the persisting flush runs (and for --no-enrich runs).
        """
        still_visible = 0
        not_seen = 0
        healed = 0
        for row in self.preexisting_rows:
            job = self._reseen_for(row)
            if job is None:
                not_seen += 1
                continue
            still_visible += 1
            url = (row.get("Link") or "").strip()
            if (
                url
                and url not in self._original_desc_urls
                and (job.get("description_text") or "").strip()
            ):
                healed += 1
        return still_visible, not_seen, healed

    def flush(self) -> None:
        """Merge this run's changes into jobs.csv as it is on disk now.

        The file is re-read on every flush and only cells the program changed
        are written; a cell the user changed since the program last read or
        wrote it keeps the user's text, and every other cell keeps its exact
        text. Row order and deletions are the file's and user-added columns are
        kept, but columns are written in ``header`` order, added ones last.
        Baselines advance only after a successful write, so a failed flush is
        retried in full by the next one.

        Read and write happen under one held ``_rows_lock`` + ``file_lock`` so
        a flush is atomic relative to an append. The locks are held only for the
        rewrite, never across the slow LLM calls that produced the updates.

        Raises ``OSError`` on a write failure -- the caller decides whether to
        degrade (periodic flush) or propagate (final flush). See
        :meth:`flush_periodic`.
        """
        from daily_driver.plugins.job_search.scraper.csv_io import (
            atomic_write_rows,
            read_rows,
        )
        from daily_driver.plugins.job_search.scraper.descriptions import (
            atomic_write_descriptions,
        )

        with self._rows_lock, self._disk_lock():
            self._require_file()
            disk_header, disk_rows = read_rows(self.csv_path)
            self._require_link_column(disk_header)
            out_header = self.header + [
                column for column in disk_header if column not in self.header
            ]
            matches = self._match_tracked(disk_rows)
            self._report_missing(disk_rows, matches)
            self._apply_run_row_upgrades(
                {
                    tracked.index
                    for row, tracked in zip(disk_rows, matches)
                    if tracked is not None
                    and tracked.jobs is self.rows
                    and _record_unedited(row, tracked.seen)
                    and normalize_status(row.get("Status") or "")
                    in ENRICH_ELIGIBLE_STATUSES
                }
            )
            out_rows: list[dict[str, str]] = []
            closed: set[str] = set()
            for on_disk, tracked in zip(disk_rows, matches):
                row = dict(on_disk)
                if tracked is not None and tracked.jobs is not None:
                    changes = {
                        column: value
                        for column, value in tracked.jobs[tracked.index]
                        .to_csv_row()
                        .items()
                        if value != tracked.held.get(column, "")
                    }
                    if not _record_unedited(on_disk, tracked.seen):
                        changes.pop("Source", None)
                        changes.pop("Link", None)
                    # A rescan can write board pay after this model was read
                    # from a blank cell; the review's result must not replace it.
                    if comp_is_fillable(
                        tracked.held.get("Comp", "")
                    ) and not comp_is_fillable(tracked.seen.get("Comp", "")):
                        changes.pop("Comp", None)
                    _merge_cells(row, changes, on_disk, tracked.seen)
                if tracked is None or tracked.jobs is not self.rows:
                    self._apply_rescan_updates(row, on_disk, tracked)
                if url := self._apply_closure(row):
                    closed.add(url)
                out_rows.append(row)
            self.closures = {url: self.closures[url] for url in closed}
            # Detail enrichment sets description_text via with_updates directly
            # on sink.rows / sink.folded_rows, never through append_source --
            # fold both lists' current descriptions in here so flush is the one
            # place that reliably observes every description, however it was
            # filled. Folded BEFORE the no-churn check: a description-only
            # heal (a fetch while every jobs.csv cell stays identical) must
            # still persist the sidecar below, or the fetch repeats every run.
            for enriched_job in [*self.rows, *self.folded_rows]:
                if (
                    enriched_job.url
                    and enriched_job.description_text
                    and self._descriptions.get(enriched_job.url)
                    != enriched_job.description_text
                ):
                    self._descriptions[enriched_job.url] = enriched_job.description_text
                    self._descriptions_dirty = True
            csv_unchanged = False
            if self.skip_flush_if_unchanged:
                # No-churn: skip the write (and the lazy backup) when the file
                # already holds exactly these rows.
                projected = [
                    {c: row.get(c, "") for c in out_header} for row in out_rows
                ]
                csv_unchanged = disk_header == out_header and disk_rows == projected
            if not csv_unchanged:
                # Fire the one-shot pre-write hook (backfill's lazy backup)
                # BEFORE the write, inside the lock, so the backup snapshots the
                # on-disk state that this write is about to replace.
                if self.pre_write_hook is not None and not self._pre_write_done:
                    self.pre_write_hook()
                    self._pre_write_done = True
                atomic_write_rows(self.csv_path, out_header, out_rows)
            self._advance_baselines(disk_rows, out_rows, matches)
            self.closed_links |= closed
            self.closures = {}
            if self._descriptions_dirty:
                atomic_write_descriptions(self.csv_path, self._descriptions)
                self._descriptions_dirty = False

    def _require_link_column(self, header: list[str]) -> None:
        # A re-save with another separator reads as one unknown column; writing
        # against it would blank the new rows and scramble the stored ones.
        if header and "Link" not in header:
            raise OSError(
                f"{self.csv_path} has no 'Link' column; save it as a "
                "comma-separated file"
            )

    def _report_missing(
        self,
        disk_rows: list[dict[str, str]],
        matches: list[_TrackedRow | None],
    ) -> None:
        """Warn about results and closures that have no row to land on."""
        matched = {id(tracked) for tracked in matches if tracked is not None}
        for tracked in self._tracked:
            if tracked.jobs is None or tracked.reported_missing:
                continue
            if id(tracked) in matched:
                continue
            current = tracked.jobs[tracked.index].to_csv_row()
            if any(
                value != tracked.held.get(column, "")
                for column, value in current.items()
            ):
                tracked.reported_missing = True
                log.warning(
                    "jobs.csv no longer has the row for %s %s; its new results "
                    "are not saved",
                    tracked.seen.get("Company", ""),
                    tracked.seen.get("Link", ""),
                )
        links = {(row.get("Link") or "").strip() for row in disk_rows}
        # Flush drops these closures, so each is reported once.
        for url in self.closures.keys() - links:
            log.warning("Board-diff: not closing %s; jobs.csv has no such row", url)

    def _advance_baselines(
        self,
        disk_rows: list[dict[str, str]],
        out_rows: list[dict[str, str]],
        matches: list[_TrackedRow | None],
    ) -> None:
        """Record the cells just written as the program's own.

        Cells the user won are left behind on purpose, so they keep winning.
        """
        for on_disk, row, tracked in zip(disk_rows, out_rows, matches):
            if tracked is None:
                continue
            current = (
                {} if tracked.jobs is None else tracked.jobs[tracked.index].to_csv_row()
            )
            for column, value in row.items():
                if value != on_disk.get(column):
                    tracked.seen[column] = value
                    if column in current:
                        tracked.held[column] = current[column]

    def mark_degraded(self, reason: str) -> None:
        """Record that this run's persistence did not proceed cleanly.

        Sticky and shared by every flush path that can fail: a run-ending
        exit gate checks ``persistence_degraded`` alone, so every failure --
        a periodic in-loop flush or a one-shot final flush -- must set it
        through this one place rather than each caller poking the two
        attributes itself. ``_degraded_reason`` always reflects the most
        recent failure.
        """
        self._degraded_reason = reason
        self.persistence_degraded = True

    def flush_periodic(self) -> None:
        """Best-effort flush for the in-loop resilience hook.

        A periodic flush that fails must NOT abort enrichment -- the in-memory
        state is intact and the final flush will retry. Instead it sets the
        sticky ``persistence_degraded`` flag (logged once at WARN as a
        PERSISTENCE failure, distinct from an enrichment failure) so run() can
        surface it at the end. Distinguishing this from an enrichment failure is
        the whole point: repeated disk errors must not masquerade as a healthy
        run while hours of enrichment live only in memory.
        """
        try:
            self.flush()
        except OSError as exc:
            already_degraded = self.persistence_degraded
            self.mark_degraded(str(exc))
            if not already_degraded:
                log.warning(
                    "PERSISTENCE failure: periodic save of %s failed (%s); "
                    "enrichment continues in memory and the final save will "
                    "retry",
                    self.csv_path,
                    exc,
                )
