"""Hand edits to jobs.csv survive `jobs run` and `jobs backfill`.

jobs.csv is user-editable at any time, including while a run is working, so a
rewrite may change only the cells the program itself changed, and a cell the
user changed in the meantime wins.
"""

from __future__ import annotations

import csv
import json
import logging
import threading
from pathlib import Path
from typing import Any

import pytest

from daily_driver.core.providers import ProviderConfig, resolve_providers
from daily_driver.plugins.job_search.scraper import closure, csv_io, runner
from daily_driver.plugins.job_search.scraper.context import ScraperError
from daily_driver.plugins.job_search.scraper.csv_io import CANONICAL_HEADER
from daily_driver.plugins.job_search.scraper.descriptions import (
    atomic_write_descriptions,
)
from daily_driver.plugins.job_search.scraper.models import EnrichedJob
from tests.test_plugins.job_search.scraper.test_board_diff_closure import (
    _fake_scrape_with_enumeration,
    _row,
)
from tests.test_plugins.job_search.scraper.test_run_backlog_enrich import (
    _fake_scrape_returning,
    _no_archive,
    _preexisting_row,
)
from tests.test_plugins.job_search.scraper.test_run_resilience import (
    _board_twin,
    _enrich_plugin,
    _linkedin_row,
    _read_csv,
    _rescan_sink,
    _scraped,
    _seed_jobs_csv,
    _serial_ctx,
    _us_remote_plugin,
)


def _edit_csv(
    csv_path: Path, company: str, extra_columns: tuple[str, ...] = (), **cells: str
) -> None:
    """Rewrite one row the way a spreadsheet save would."""
    with open(csv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = list(reader.fieldnames or [])
        rows = list(reader)
    header += [column for column in extra_columns if column not in header]
    for row in rows:
        if row["Company"] == company:
            row.update(cells)
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, restval="")
        writer.writeheader()
        writer.writerows(rows)


def _ai_that_edits(
    monkeypatch: pytest.MonkeyPatch, edit: Any, reply: str | None = None
) -> None:
    """Stub the AI so the first call performs a mid-run hand edit."""
    from daily_driver.integrations import provider as ai

    pending = [edit]

    def invoke(*_args: Any, **_kwargs: Any) -> str:
        if pending:
            pending.pop()()
        if reply is not None:
            return reply
        return json.dumps({"fit": 3, "notes": "AI note"})

    monkeypatch.setattr(ai, "invoke", invoke)


def _run(tmp_path: Path) -> None:
    rc = runner.run(
        _enrich_plugin(),
        tmp_path,
        tmp_path,
        provider=_serial_ctx().provider,
        no_enrich=False,
    )
    assert rc == 0


def _backfill(tmp_path: Path) -> None:
    runner.run_backfill(
        _enrich_plugin(),
        tmp_path / "jobs.csv",
        tmp_path,
        provider=_serial_ctx().provider,
        fetch_descriptions=False,
    )


@pytest.mark.parametrize("reply", [None, "not json at all"])
def test_run_keeps_edits_made_to_a_backlog_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reply: str | None
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_preexisting_row("https://old/1", "Acme")])
    atomic_write_descriptions(csv_path, {"https://old/1": "infra role"})
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning([]))
    _ai_that_edits(
        monkeypatch,
        lambda: _edit_csv(
            csv_path, "Acme", Status="applied", Notes="MY NOTE", Comp="$999k", Fit="9"
        ),
        reply,
    )

    _run(tmp_path)

    row = _read_csv(csv_path)[0]
    assert (row["Status"], row["Notes"], row["Comp"], row["Fit"]) == (
        "applied",
        "MY NOTE",
        "$999k",
        "9",
    )


def test_run_keeps_edits_made_to_a_row_it_just_added(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    new = [_scraped("https://new/1", "Charlie", comp="$200k", description_text="d")]
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning(new))
    _ai_that_edits(
        monkeypatch,
        lambda: _edit_csv(
            csv_path,
            "Charlie",
            ("Priority",),
            Status="applied",
            Notes="MY NOTE",
            Priority="high",
        ),
    )

    _run(tmp_path)

    rows = _read_csv(csv_path)
    assert len(rows) == 1
    assert rows[0]["Status"] == "applied"
    assert rows[0]["Notes"] == "MY NOTE"
    assert rows[0]["Priority"] == "high"
    # Cells the user left alone still receive the run's result.
    assert rows[0]["Fit"] == "3"


def test_run_leaves_a_row_deleted_mid_run_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    new = [_scraped("https://new/1", "Charlie", comp="$200k", description_text="d")]
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning(new))
    _ai_that_edits(monkeypatch, lambda: _seed_jobs_csv(csv_path, []))

    _run(tmp_path)

    assert _read_csv(csv_path) == []


@pytest.mark.parametrize(
    ("edit", "status", "notes_start"),
    [
        ({"Status": "applied", "Notes": "MY NOTE"}, "applied", "MY NOTE"),
        ({"Notes": "MY NOTE"}, "closed", "MY NOTE | [closed: board-diff"),
    ],
)
def test_closure_respects_edits_made_during_the_scrape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    edit: dict[str, str],
    status: str,
    notes_start: str,
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_row("https://x/gone", "Acme")])
    closure.save_misses(csv_path, {"https://x/gone": 1})
    scrape = _fake_scrape_with_enumeration(set())

    def scrape_while_editing(*args: Any, **kwargs: Any) -> Any:
        result = scrape(*args, **kwargs)
        _edit_csv(csv_path, "Acme", **edit)
        return result

    monkeypatch.setattr(runner, "run_all_scrapers", scrape_while_editing)

    assert runner.run(_us_remote_plugin(), tmp_path, tmp_path, no_enrich=True) == 0

    row = _read_csv(csv_path)[0]
    assert row["Status"] == status
    assert row["Notes"].startswith(notes_start)


def test_backfill_keeps_edits_made_while_it_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(
        csv_path,
        [
            _preexisting_row("https://old/1", "Acme"),
            _preexisting_row("https://old/2", "Bravo", status="applied"),
        ],
    )
    atomic_write_descriptions(csv_path, {"https://old/1": "infra role"})
    _ai_that_edits(
        monkeypatch, lambda: _edit_csv(csv_path, "Bravo", Notes="called them")
    )

    _backfill(tmp_path)

    rows = {row["Company"]: row for row in _read_csv(csv_path)}
    assert rows["Acme"]["Fit"] == "3"
    assert rows["Bravo"]["Notes"] == "called them"


# ── Unparseable cells ────────────────────────────────────────────────────────

_DATE_COLUMNS = (
    "Date Found",
    "Date Applied",
    "Date Verified",
    "Date Enriched",
    "Date Closed",
)


@pytest.mark.parametrize("column", _DATE_COLUMNS)
def test_from_csv_row_tolerates_a_non_iso_date(column: str) -> None:
    cells = _preexisting_row("https://old/1", "Acme")
    cells[column] = "12/3/2026"

    assert EnrichedJob.from_csv_row(cells).company == "Acme"


def test_from_csv_row_tolerates_a_short_row() -> None:
    cells: dict[str, Any] = dict.fromkeys(CANONICAL_HEADER)
    cells.update(Status="found", Company="Acme", Role="SRE")

    job = EnrichedJob.from_csv_row(cells)

    assert (job.company, job.status, job.notes) == ("Acme", "found", "")


@pytest.mark.parametrize("command", [_run, _backfill])
def test_unparseable_cells_do_not_stop_the_command_and_stay_as_typed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: Any
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    typed = _preexisting_row("https://old/1", "Acme")
    typed.update({"Date Found": "12/3/2026", "Date Applied": "last week"})
    triaged = _preexisting_row("https://old/2", "Bravo", status="applied")
    triaged.update({"Fit": "strong", "Date Found": "", "Date Verified": ""})
    _seed_jobs_csv(
        csv_path, [typed, triaged, _preexisting_row("https://old/3", "Cobalt")]
    )
    with open(csv_path, "a", newline="", encoding="utf-8") as handle:
        handle.write("found,Shorty,SRE\r\n")
    atomic_write_descriptions(
        csv_path, {"https://old/1": "infra", "https://old/3": "sre"}
    )
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning([]))
    _ai_that_edits(monkeypatch, lambda: None)

    command(tmp_path)

    rows = {row["Company"]: row for row in _read_csv(csv_path)}
    assert rows["Cobalt"]["Fit"] == "3"
    assert rows["Acme"]["Fit"] == "3"
    assert rows["Acme"]["Date Found"] == "12/3/2026"
    assert rows["Acme"]["Date Applied"] == "last week"
    assert rows["Bravo"]["Fit"] == "strong"
    assert rows["Bravo"]["Date Found"] == ""
    assert rows["Bravo"]["Date Verified"] == ""
    assert rows["Shorty"]["Status"] == "found"


# ── Rows that share a Link ───────────────────────────────────────────────────


def _shared_link_rows() -> list[dict[str, str]]:
    return [
        _preexisting_row("https://dup/1", "Acme"),
        _preexisting_row("https://dup/1", "Bravo", status="applied"),
    ]


def _assert_untouched_triaged_row(csv_path: Path, notes: str) -> None:
    rows = {row["Company"]: row for row in _read_csv(csv_path)}
    assert (rows["Bravo"]["Fit"], rows["Bravo"]["Notes"]) == ("", notes)


@pytest.mark.parametrize("command", [_run, _backfill])
@pytest.mark.parametrize("resort", [False, True])
def test_a_score_never_lands_on_another_row_with_the_same_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: Any, resort: bool
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    found, applied = _shared_link_rows()
    applied["Notes"] = "" if resort else "spoke to Bob"
    _seed_jobs_csv(csv_path, [found, applied])
    atomic_write_descriptions(csv_path, {"https://dup/1": "infra role"})
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning([]))
    _ai_that_edits(
        monkeypatch,
        (
            (lambda: _seed_jobs_csv(csv_path, [applied, found]))
            if resort
            else (lambda: None)
        ),
    )

    command(tmp_path)

    _assert_untouched_triaged_row(csv_path, applied["Notes"])
    rows = {row["Company"]: row for row in _read_csv(csv_path)}
    assert rows["Acme"]["Fit"] == "3"


# ── A file saved without a final newline ─────────────────────────────────────


def test_a_new_job_is_not_glued_onto_a_last_line_without_a_newline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_preexisting_row("https://old/1", "Acme")])
    csv_path.write_bytes(csv_path.read_bytes().rstrip(b"\r\n"))
    atomic_write_descriptions(csv_path, {"https://old/1": "infra role"})
    new = [
        _scraped("https://new/1", "New1", comp="$1k", description_text="d"),
        _scraped("https://new/2", "New2", comp="$1k", description_text="d"),
    ]
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning(new))
    _ai_that_edits(monkeypatch, lambda: None)

    _run(tmp_path)

    rows = {row["Company"]: row for row in _read_csv(csv_path)}
    assert set(rows) == {"Acme", "New1", "New2"}
    assert rows["Acme"]["Date Closed"] == ""


def test_an_archived_row_is_not_glued_onto_a_last_line_without_a_newline(
    tmp_path: Path,
) -> None:
    from daily_driver.plugins.job_search.scraper.csv_io import append_rows

    archive = tmp_path / "jobs-archive.csv"
    _seed_jobs_csv(archive, [_preexisting_row("https://old/1", "Acme")])
    archive.write_bytes(archive.read_bytes().rstrip(b"\r\n"))

    append_rows(archive, CANONICAL_HEADER, [_preexisting_row("https://o/2", "Bravo")])

    assert [row["Company"] for row in _read_csv(archive)] == ["Acme", "Bravo"]


# ── Closures ─────────────────────────────────────────────────────────────────


def test_closure_decided_during_a_flush_is_not_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The overlap wave flushes on its own thread while the run decides closures."""
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_row("https://x/gone", "Acme")])
    closure.save_misses(csv_path, {"https://x/gone": 1})
    sinks: list[Any] = []
    real_init = runner._JobSink.__init__

    def capturing_init(self: Any, **kwargs: Any) -> None:
        real_init(self, **kwargs)
        sinks.append(self)

    monkeypatch.setattr(runner._JobSink, "__init__", capturing_init)
    writing, release = threading.Event(), threading.Event()
    real_write = csv_io.atomic_write_rows

    def slow_first_write(*args: Any) -> None:
        if not writing.is_set():
            writing.set()
            release.wait(5)
        real_write(*args)

    monkeypatch.setattr(csv_io, "atomic_write_rows", slow_first_write)
    scrape = _fake_scrape_with_enumeration(set())
    flusher: list[threading.Thread] = []

    def scrape_during_a_flush(*args: Any, **kwargs: Any) -> Any:
        flusher.append(threading.Thread(target=sinks[0].flush))
        flusher[0].start()
        assert writing.wait(5)
        threading.Timer(0.3, release.set).start()
        return scrape(*args, **kwargs)

    monkeypatch.setattr(runner, "run_all_scrapers", scrape_during_a_flush)

    assert runner.run(_us_remote_plugin(), tmp_path, tmp_path, no_enrich=True) == 0
    flusher[0].join(5)

    assert _read_csv(csv_path)[0]["Status"] == "closed"


def test_a_closed_row_is_not_scored_in_the_same_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_row("https://x/gone", "Acme")])
    atomic_write_descriptions(csv_path, {"https://x/gone": "infra role"})
    closure.save_misses(csv_path, {"https://x/gone": 1})
    monkeypatch.setattr(
        runner, "run_all_scrapers", _fake_scrape_with_enumeration(set())
    )
    _ai_that_edits(monkeypatch, lambda: None)

    _run(tmp_path)

    row = _read_csv(csv_path)[0]
    assert row["Fit"] == ""
    assert row["Notes"].startswith("[closed: board-diff")


def test_a_skipped_closure_is_not_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_row("https://x/gone", "Acme")])
    closure.save_misses(csv_path, {"https://x/gone": 1})
    scrape = _fake_scrape_with_enumeration(set())

    def scrape_while_editing(*args: Any, **kwargs: Any) -> Any:
        _edit_csv(csv_path, "Acme", Status="applied")
        return scrape(*args, **kwargs)

    monkeypatch.setattr(runner, "run_all_scrapers", scrape_while_editing)

    assert runner.run(_us_remote_plugin(), tmp_path, tmp_path, no_enrich=True) == 0

    manifest = json.loads((tmp_path / "jobs-last-run.json").read_text())
    assert manifest["closed_verified"] == 0


# ── Matching, baselines and the file going away ──────────────────────────────


def test_a_renamed_company_still_receives_its_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_preexisting_row("https://old/1", "Acme")])
    atomic_write_descriptions(csv_path, {"https://old/1": "infra role"})
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning([]))
    _ai_that_edits(
        monkeypatch, lambda: _edit_csv(csv_path, "Acme", Company="Acme Corp")
    )

    _run(tmp_path)

    row = _read_csv(csv_path)[0]
    assert (row["Company"], row["Fit"]) == ("Acme Corp", "3")


def _upgrade_pair(sink: Any) -> None:
    sink.append_source(
        "linkedin",
        [_scraped("https://linkedin.com/jobs/view/1", "Acme", source="linkedin")],
    )
    sink.append_source("greenhouse", [_board_twin()])


def test_a_score_lands_after_an_earlier_flush_upgraded_the_row(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)
    _upgrade_pair(sink)
    sink.flush()
    sink.rows[0] = sink.rows[0].with_updates(fit=7)

    sink.flush()

    row = _read_csv(csv_path)[0]
    assert (row["Source"], row["Fit"]) == ("Greenhouse (acme)", "7")


def test_flush_refuses_to_replace_a_missing_file(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    csv_path.unlink()

    with pytest.raises(OSError):
        sink.flush()
    with pytest.raises(ScraperError):
        sink.append_source("remoteok", [_scraped("https://new/1", "NewCo")])

    assert not csv_path.exists()


def test_results_with_no_matching_row_warn_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)
    sink.append_source("remoteok", [_scraped("https://new/1", "NewCo")])
    _seed_jobs_csv(csv_path, [])
    sink.rows[0] = sink.rows[0].with_updates(fit=7)
    sink.closures = {"https://x/gone": {"Date Closed": "2026-07-03"}}

    with caplog.at_level(logging.WARNING, logger="daily_driver"):
        sink.flush()
        sink.flush()

    # caplog can hold one record twice (root and package handlers).
    records = {id(record): record for record in caplog.records}
    messages = [record.getMessage() for record in records.values()]
    assert sum("https://new/1" in message for message in messages) == 1
    assert sum("https://x/gone" in message for message in messages) == 1


def test_an_unreadable_header_fails_the_source_not_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)

    def denied(_path: Path) -> list[str]:
        raise PermissionError("denied")

    monkeypatch.setattr(csv_io, "read_header", denied)

    with pytest.raises(ScraperError):
        sink.append_source("remoteok", [_scraped("https://new/1", "NewCo")])


# ── Board upgrades ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("edit", [{"Source": "referral"}, {"Link": "https://mine/1"}])
@pytest.mark.parametrize("added_this_run", [False, True])
def test_no_board_upgrade_once_source_or_link_was_edited(
    tmp_path: Path, edit: dict[str, str], added_this_run: bool
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [] if added_this_run else [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    if added_this_run:
        _upgrade_pair(sink)
    else:
        sink.append_source("greenhouse", [_board_twin()])
    before = _read_csv(csv_path)[0]
    _edit_csv(csv_path, "Acme", **edit)

    sink.flush()

    row = _read_csv(csv_path)[0]
    expected = {**before, **edit}
    assert (row["Source"], row["Link"]) == (expected["Source"], expected["Link"])
    assert sink.upgraded == 0


def test_an_upgrade_retried_after_a_failed_save_counts_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    sink.append_source("greenhouse", [_board_twin()])
    real_write = csv_io.atomic_write_rows

    def failing(*_args: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(csv_io, "atomic_write_rows", failing)
    sink.flush_periodic()
    monkeypatch.setattr(csv_io, "atomic_write_rows", real_write)

    sink.flush()

    assert _read_csv(csv_path)[0]["Source"] == "Greenhouse (acme)"
    assert sink.upgraded == 1


# ── A file re-saved in another encoding ──────────────────────────────────────


def test_a_non_utf8_save_mid_run_is_reported_as_a_failed_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_archive(monkeypatch)
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_preexisting_row("https://old/1", "Acme")])
    atomic_write_descriptions(csv_path, {"https://old/1": "infra role"})
    monkeypatch.setattr(runner, "run_all_scrapers", _fake_scrape_returning([]))

    def resave_as_cp1252() -> None:
        _edit_csv(csv_path, "Acme", Notes="café")
        csv_path.write_bytes(csv_path.read_text(encoding="utf-8").encode("cp1252"))

    _ai_that_edits(monkeypatch, resave_as_cp1252)

    with pytest.raises(OSError, match="UTF-8"):
        _run(tmp_path)

    assert "café" in csv_path.read_text(encoding="cp1252")


def test_csv_readers_raise_oserror_for_a_non_utf8_file(tmp_path: Path) -> None:
    from daily_driver.plugins.job_search.scraper.csv_io import read_header, read_rows

    csv_path = tmp_path / "jobs.csv"
    csv_path.write_bytes("Company,café\r\n".encode("cp1252"))

    for read in (read_header, read_rows):
        with pytest.raises(OSError, match="UTF-8"):
            read(csv_path)


def test_run_start_on_a_non_utf8_file_says_to_save_it_as_utf8(tmp_path: Path) -> None:
    from daily_driver.plugins.job_search.scraper.csv_io import load_existing_jobs

    csv_path = tmp_path / "jobs.csv"
    csv_path.write_bytes("Company,Role,Link\r\ncafé,SRE,x\r\n".encode("cp1252"))

    with pytest.raises(ScraperError, match="save it as UTF-8"):
        load_existing_jobs(csv_path)


# ── Faults found by review ───────────────────────────────────────────────────


def test_backlog_review_does_not_overwrite_board_pay_from_this_run(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    jobs = [EnrichedJob.from_csv_row(sink.preexisting_rows[0])]
    sink.append_source("greenhouse", [_board_twin(comp="$200k")])
    sink.flush()
    sink.fold(jobs, [0])
    jobs[0] = jobs[0].with_updates(comp="Not listed", fit=7)

    sink.flush()

    row = _read_csv(csv_path)[0]
    assert (row["Comp"], row["Fit"]) == ("$200k", "7")


@pytest.mark.parametrize("save", ["append", "flush"])
def test_a_file_resaved_with_another_separator_is_left_alone(
    tmp_path: Path, save: str
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    resaved = csv_path.read_text(encoding="utf-8").replace(",", ";")
    csv_path.write_text(resaved, encoding="utf-8")

    if save == "append":
        with pytest.raises(ScraperError, match="Link"):
            sink.append_source("remoteok", [_scraped("https://new/1", "NewCo")])
    else:
        with pytest.raises(OSError, match="Link"):
            sink.flush()

    assert csv_path.read_text(encoding="utf-8") == resaved


def test_a_failed_backup_is_retried_before_the_next_save(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    before = csv_path.read_bytes()
    attempts: list[bytes] = []

    def backup() -> None:
        attempts.append(csv_path.read_bytes())
        if len(attempts) == 1:
            raise OSError("disk full")

    sink.pre_write_hook = backup
    sink.set_closures(
        {"https://linkedin.com/jobs/view/1": {"Date Closed": "2026-07-03"}}
    )
    sink.flush_periodic()
    sink.flush()

    assert attempts == [before, before]


def test_user_edit_survives_a_later_flush_with_a_new_result(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)
    sink.append_source("remoteok", [_scraped("https://new/1", "NewCo")])
    _edit_csv(csv_path, "NewCo", Notes="MY NOTE")
    sink.flush()
    sink.rows[0] = sink.rows[0].with_updates(notes="AI note")
    sink.flush()
    assert _read_csv(csv_path)[0]["Notes"] == "MY NOTE"


def test_triaged_run_row_is_not_upgraded(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)
    _upgrade_pair(sink)
    before = _read_csv(csv_path)[0]
    _edit_csv(csv_path, "Acme", Status="applied")
    sink.flush()
    row = _read_csv(csv_path)[0]
    assert (row["Source"], row["Link"]) == (before["Source"], before["Link"])


def test_source_edit_after_failed_save_blocks_link_too(
    tmp_path: Path, monkeypatch: Any
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [])
    sink = _rescan_sink(csv_path, tmp_path)
    _upgrade_pair(sink)
    before = _read_csv(csv_path)[0]
    real_write = csv_io.atomic_write_rows

    def failing(*_args: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(csv_io, "atomic_write_rows", failing)
    sink.flush_periodic()
    monkeypatch.setattr(csv_io, "atomic_write_rows", real_write)
    _edit_csv(csv_path, "Acme", Source="referral")
    sink.flush()
    row = _read_csv(csv_path)[0]
    assert (row["Source"], row["Link"]) == ("referral", before["Link"])


def test_twin_rows_resorted_keep_their_own_results(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    found = _preexisting_row("https://dup/1", "Acme")
    applied = _preexisting_row("https://dup/1", "Acme", status="applied")
    _seed_jobs_csv(csv_path, [found, applied])
    sink = _rescan_sink(csv_path, tmp_path)
    jobs = [EnrichedJob.from_csv_row(found)]
    sink.fold(jobs, [0])
    jobs[0] = jobs[0].with_updates(fit=3)
    _seed_jobs_csv(csv_path, [applied, found])
    sink.flush()
    assert {row["Status"]: row["Fit"] for row in _read_csv(csv_path)} == {
        "applied": "",
        found["Status"]: "3",
    }


def test_deleted_twin_link_score_not_given_to_renamed_survivor(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    bravo = _preexisting_row("https://dup/1", "Bravo", status="applied")
    acme = _preexisting_row("https://dup/1", "Acme")
    _seed_jobs_csv(csv_path, [bravo, acme])
    sink = _rescan_sink(csv_path, tmp_path)
    jobs = [EnrichedJob.from_csv_row(acme)]
    sink.fold(jobs, [1])
    jobs[0] = jobs[0].with_updates(fit=3)
    _seed_jobs_csv(csv_path, [{**bravo, "Company": "Bravo Inc"}])
    sink.flush()
    assert _read_csv(csv_path)[0]["Fit"] == ""


def test_closure_stays_pending_after_a_failed_save(
    tmp_path: Path, monkeypatch: Any
) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_row("https://x/gone", "Acme")])
    sink = _rescan_sink(csv_path, tmp_path)
    sink.set_closures({"https://x/gone": {"Date Closed": "2026-07-03"}})
    real_write = csv_io.atomic_write_rows

    def failing(*_args: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(csv_io, "atomic_write_rows", failing)
    sink.flush_periodic()
    monkeypatch.setattr(csv_io, "atomic_write_rows", real_write)
    sink.flush()
    assert _read_csv(csv_path)[0]["Status"] == "closed"


def test_rescan_keeps_a_hand_edited_date_verified(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    _seed_jobs_csv(csv_path, [_linkedin_row()])
    sink = _rescan_sink(csv_path, tmp_path)
    sink.append_source("greenhouse", [_board_twin()])
    _edit_csv(csv_path, "Acme", **{"Date Verified": "1999-01-01"})
    sink.flush()
    assert _read_csv(csv_path)[0]["Date Verified"] == "1999-01-01"


def test_overriding_opencode_keeps_its_text_files() -> None:
    user = {"opencode": ProviderConfig.model_validate({"model": "x/y"})}
    child = {
        "mine": ProviderConfig.model_validate(
            {"parent_provider": "opencode", "model": "x/y"}
        )
    }
    assert resolve_providers(user)["opencode"].text_files
    assert resolve_providers(child)["mine"].text_files
