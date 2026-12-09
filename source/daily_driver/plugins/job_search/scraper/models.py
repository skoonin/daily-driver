"""Typed pipeline records for the scraper.

Three-stage taxonomy: every job flows
    RawScrapedJob -> NormalizedJob -> EnrichedJob

Each stage is immutable (frozen=True). Transitions use model_copy(update=...)
or explicit `.from_raw()` / `.from_normalized()` helpers that return the next
stage's instance.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    Literal,
    Protocol,
    runtime_checkable,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from daily_driver.core.logging import get_logger
from daily_driver.core.statuses import normalize_status
from daily_driver.plugins.job_search import JOBS_RECOMMENDED_STATUSES

if TYPE_CHECKING:
    from daily_driver.plugins.job_search.scraper.context import ScrapeContext

log = get_logger(__name__)

# Fit scores are bounded 1-10 at the model (EnrichedJob.fit). Out-of-range
# values from a sloppy provider or a hand-edited cell are clamped here, never
# raised, so one bad value cannot abort a whole backfill/run.
FIT_MIN = 1
FIT_MAX = 10


def clamp_fit(score: int) -> int:
    """Clamp a fit score into the model's 1-10 bound."""
    return max(FIT_MIN, min(score, FIT_MAX))


# The job_search lifecycle vocabulary. jobs.csv Status values and tracker
# `job`-category statuses share the same normalization/warning machinery
# (core.statuses), but each domain owns its own recommended set — these need
# not match the tracker's generic set. `found` is the default for a freshly
# scraped row.
JOBS_DEFAULT_STATUS = "found"


# Statuses surfaced in jobs.csv but excluded from the costly LLM enrichment
# pass (fit/notes): kept for visibility, not worth spending enrichment calls on.
ENRICH_SKIP_STATUSES: frozenset[str] = frozenset({"skipped"})

# Only freshly-found and explicitly-pending rows are worth (re-)enriching: once a
# row reaches a triaged state (applied, interviewing, rejected, dropped, closed,
# skipped) its Fit/Notes are settled, so the enrichment gate is an allowlist, not
# a denylist. Blank/unrecognized statuses are excluded -- enrichment only acts on
# rows the user has left in the active funnel.
ENRICH_ELIGIBLE_STATUSES: frozenset[str] = frozenset({"found", "pending"})


NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def parse_fit(value: Any) -> int | None:
    """Coerce a stored fit cell to a bare int, or None when unparseable.

    The Fit column holds a bare integer (the ratified contract). Readers stay
    tolerant of legacy ``"7/10"`` cells by parsing the leading integer; a
    rewrite leaves such a cell as typed unless the Fit value itself changes.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        leading = value.strip().split("/", 1)[0].strip()
        # isascii guard: bare .isdigit() accepts Unicode digits (e.g. superscript
        # "⁷") that int() then rejects with ValueError.
        if leading.isascii() and leading.isdigit():
            return int(leading)
    return None


def parse_fit_cell(value: Any, *, company: str = "unknown") -> int | None:
    """Read a stored Fit cell into a bounded int, never raising.

    Wraps ``parse_fit`` for the CSV read path: a non-empty cell that fails to
    parse logs a warning and yields ``None`` (the W1.1 dropped-Fit warning,
    re-homed from the deleted ``_dict_to_row``); an out-of-range value is
    clamped to 1-10 with a warning so a legacy or hand-edited ``"15"`` cell can
    never abort a backfill at construction time.
    """
    fit = parse_fit(value)
    if fit is None:
        raw = value if isinstance(value, str) else ""
        if raw.strip():
            log.warning("dropping unparseable Fit cell %r for %s", raw, company)
        return None
    clamped = clamp_fit(fit)
    if clamped != fit:
        log.warning(
            "Fit %d out of range [1,10] for %s, clamped to %d",
            fit,
            company,
            clamped,
        )
    return clamped


def _parse_k_salary(s: str) -> int | None:
    """Parse a salary amount that may use K/M shorthand into a plain integer.

    Greenhouse boards (e.g. Anthropic) post "$150K-$200K" instead of full numbers.
    Returns None on unrecognized input so callers leave comp blank.
    """
    s = s.replace(",", "").strip()
    try:
        if s.upper().endswith("K"):
            return int(float(s[:-1]) * 1_000)
        if s.upper().endswith("M"):
            return int(float(s[:-1]) * 1_000_000)
        return int(float(s))
    except (ValueError, TypeError):
        return None


@dataclass(frozen=True)
class SaturationRecord:
    """One truncated query: it returned its full cap, so coverage is incomplete.

    ``kind``: "cap" -- returned hit the limit the call was made with (raise
    the source's limit or split the query); "plateau" -- LinkedIn stopped a
    larger request early, at or past its ~100-row per-IP rate-limit zone
    (unreachable without proxies). Both mean the window holds more matches
    than the run saw.
    """

    source: str
    query: str
    returned: int
    requested: int
    kind: Literal["cap", "plateau"]


class RawScrapedJob(BaseModel):
    """Wire-format record from a scraper adapter.

    ``extra="ignore"`` — third-party libraries (jobspy especially) evolve
    their output schema; tolerating unknown keys is the right boundary policy.
    """

    model_config = ConfigDict(frozen=True, extra="ignore", str_strip_whitespace=True)

    company: str
    role: NonEmptyStr
    url: str
    source: NonEmptyStr
    location: str = ""
    comp_display: str = ""
    date_found: dt.date = Field(default_factory=lambda: dt.date.today())  # noqa: DTZ011

    @field_validator("url")
    @classmethod
    def _strip_url(cls, v: str) -> str:
        return v.strip()


# Source-cell prefixes of the board-backed (ATS) sources. These sources
# enumerate a company's complete listing, so their record of a job (stable
# hosted URL, full description) is authoritative over an aggregator sighting
# of the same job (LinkedIn/Indeed URLs rot behind signup walls, and board-diff
# closure can only verify rows whose Link points at the board).
_BOARD_SOURCE_PREFIXES: dict[str, str] = {
    "Greenhouse (": "greenhouse",
    "Ashby (": "ashby",
    "Lever (": "lever",
    "Workable (": "workable",
    "Workday (": "workday",
}

BOARD_SOURCE_CANONICALS: frozenset[str] = frozenset(_BOARD_SOURCE_PREFIXES.values())


def split_source(source: str) -> tuple[str, str]:
    """Split a Source string into ``(canonical source id, board slug)``.

    Board-backed sources render as ``"Greenhouse (<board>)"``; everything else
    canonicalizes to its lowercased head ("linkedin", "remoteok", "hn jobs")
    with no board. The one parser for both the scrape wire format and the
    stored Source cell, so dedup preference and model normalization can never
    disagree about what a source string means.
    """
    for prefix, canonical in _BOARD_SOURCE_PREFIXES.items():
        if source.startswith(prefix) and source.endswith(")"):
            return canonical, source[len(prefix) : -1]
    return source.split("/")[0].lower(), ""


class NormalizedJob(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    company: str
    role: NonEmptyStr
    location: str
    url: str
    source: NonEmptyStr
    source_canonical: NonEmptyStr
    source_board: str = ""
    comp: str = ""
    date_found: dt.date

    @classmethod
    def from_raw(cls, raw: RawScrapedJob) -> NormalizedJob:
        from daily_driver.plugins.job_search.scraper.rows import (
            _REMOTE_LOCATION_ALIASES,
            _REMOTE_ROLE_SUFFIXES,
        )

        loc = raw.location.strip()
        location = "Remote" if loc.lower() in _REMOTE_LOCATION_ALIASES else loc
        role = raw.role
        rl = role.lower()
        for suf in _REMOTE_ROLE_SUFFIXES:
            if rl.endswith(suf):
                role = role[: -len(suf)].rstrip()
                break
        canonical, board = split_source(raw.source)
        return cls(
            company=raw.company,
            role=role,
            location=location,
            url=raw.url,
            source=raw.source,
            source_canonical=canonical,
            source_board=board,
            comp=raw.comp_display,
            date_found=raw.date_found,
        )


#: Comp sentinel: every comp source for the row has been checked (description
#: parsed; detail page fetched where the host serves comp) and none states
#: pay. Distinguishes "checked, absent" from a blank "not checked yet" — a
#: marked row is no longer a comp need, so it stops re-fetching every
#: backfill. A later real value may overwrite the sentinel; the sentinel
#: never overwrites a value.
COMP_NOT_LISTED = "Not listed"


def comp_is_fillable(comp: str) -> bool:
    """A Comp cell a fill path may overwrite: blank or the checked-but-absent
    mark, never a real value."""
    return comp.strip() in ("", COMP_NOT_LISTED)


class EnrichedJob(BaseModel):
    """``frozen=True`` — enrichers must return ``model_copy(update=...)``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    company: str
    role: NonEmptyStr
    location: str
    # "remote" | "hybrid" | "onsite" | "". Free-text on purpose: hand-entered
    # cells (any string) are preserved verbatim on read; the heuristic and LLM
    # tiers only ever write the four canonical values.
    remote: str = ""
    url: str
    source: NonEmptyStr
    source_canonical: NonEmptyStr
    source_board: str = ""
    comp: str = ""
    date_found: dt.date

    fit: int | None = Field(default=None, ge=1, le=10)
    notes: str = ""
    description_text: str = ""

    @property
    def has_stated_comp(self) -> bool:
        """True when Comp holds a real pay value (not blank, not the
        checked-but-absent sentinel)."""
        return bool(self.comp) and self.comp != COMP_NOT_LISTED

    # Free-text on purpose (shares the tracker's "convention, not enforcement"
    # stance): any string is accepted and preserved, but the spelling is
    # normalized (case-folded, underscores -> hyphens) so `ruled_out` and
    # `ruled-out` never diverge. The CSV write path warns once per run on
    # values outside JOBS_RECOMMENDED_STATUSES. Default is blank: a deliberately
    # empty cell must round-trip blank rather than being relabelled; only the
    # scrape path (from_normalized) sets JOBS_DEFAULT_STATUS.
    status: str = ""
    skip_reason: str = ""
    date_applied: dt.date | None = None
    # Last AFFIRMATIVE evidence this job is live: a search re-sighting, presence
    # in a full board listing, or a direct URL check. Drives `jobs prune
    # --older-than`. `jobs run` refreshes it to today for every re-seen row
    # (_JobSink._apply_rescan_updates). Falls back to Date Found on write when
    # unset -- a row never confirmed since discovery.
    date_verified: dt.date | None = None
    # Set when verification affirmatively found the posting gone (board-diff
    # miss or URL check). None == never verified closed. Written by the
    # lifecycle/verify phases; enrichment never touches it.
    date_closed: dt.date | None = None
    # UTC instant of the last fit/notes enrichment write. Distinct from
    # date_verified (date-only, prune-aging): this is a full timestamp that
    # drives the `backfill --force-update` cooldown (skip rows re-cooked within
    # the window). None == never enriched / pre-migration row.
    date_enriched: dt.datetime | None = None

    # Ordered to match the on-disk jobs.csv column layout; CANONICAL_HEADER is
    # derived from this map's key order. Headers are never migrated: a column
    # outside this map is carried through verbatim as a user-added one, so a
    # renamed cell must be fixed by hand.
    CSV_COLUMN_TO_ATTR: ClassVar[dict[str, str]] = {
        "Status": "status",
        "Company": "company",
        "Role": "role",
        "Fit": "fit",
        "Comp": "comp",
        "Location": "location",
        "Remote": "remote",
        "Notes": "notes",
        "Date Found": "date_found",
        "Date Applied": "date_applied",
        "Date Verified": "date_verified",
        "Date Enriched": "date_enriched",
        "Link": "url",
        "Source": "source",
        "Date Closed": "date_closed",
    }
    CANONICAL_HEADER: ClassVar[list[str]] = list(CSV_COLUMN_TO_ATTR)

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, v: Any) -> str:
        # Spelling only: blank stays blank (never coerced to a default), so a
        # deliberately empty cell survives a backfill/prune rewrite unchanged.
        return normalize_status(v if isinstance(v, str) else str(v))

    @classmethod
    def from_normalized(cls, n: NormalizedJob) -> EnrichedJob:
        return cls(
            # Scraped path: a fresh listing is `found`. (The read path leaves a
            # blank cell blank; the field default is "".)
            status=JOBS_DEFAULT_STATUS,
            company=n.company,
            role=n.role,
            location=n.location,
            url=n.url,
            source=n.source,
            source_canonical=n.source_canonical,
            source_board=n.source_board,
            comp=n.comp,
            date_found=n.date_found,
        )

    def with_updates(self, **updates: Any) -> EnrichedJob:
        """Return a copy with ``updates`` applied through full pydantic validation.

        ``model_copy(update=...)`` bypasses validators, so field constraints
        (e.g. ``fit`` ``ge=1``) go unenforced — the W1.1 fit-bounds finding.
        Routing every update through ``model_validate`` keeps constraints live.
        """
        return type(self).model_validate({**self.model_dump(), **updates})

    def to_csv_row(self) -> dict[str, str]:
        notes = self.notes
        if self.status in ENRICH_SKIP_STATUSES and self.skip_reason:
            notes = (
                f"{self.notes} | {self.skip_reason}".strip(" |")
                if self.notes
                else self.skip_reason
            )
        return {
            "Status": self.status,
            "Company": self.company,
            "Role": self.role,
            "Fit": "" if self.fit is None else str(self.fit),
            "Comp": self.comp,
            "Location": self.location,
            "Remote": self.remote,
            "Notes": notes,
            "Date Found": self.date_found.isoformat(),
            "Date Applied": (
                "" if self.date_applied is None else self.date_applied.isoformat()
            ),
            # Seed from Date Found on insert so prune ages from first-discovery.
            "Date Verified": (self.date_verified or self.date_found).isoformat(),
            "Date Enriched": (
                "" if self.date_enriched is None else self.date_enriched.isoformat()
            ),
            "Link": self.url,
            "Source": self.source,
            "Date Closed": (
                "" if self.date_closed is None else self.date_closed.isoformat()
            ),
        }

    @classmethod
    def from_csv_row(cls, row: dict[str, str]) -> EnrichedJob:
        """Lift one hand-editable jobs.csv row, never raising on a bad cell.

        A row shorter than the header, or a date that is not ISO 8601, reads as
        empty with a warning. Date formats are never guessed: ``12/3/2026`` is
        ambiguous.
        """

        # DictReader gives None for the cells a short row lacks.
        def _cell(column: str) -> str:
            return row.get(column) or ""

        label = f"{_cell('Company') or '(no company)'} {_cell('Link') or '(no link)'}"
        missing = [column for column, value in row.items() if value is None]
        if missing:
            log.warning(
                "jobs.csv row %s has no cell for: %s", label, ", ".join(missing)
            )

        def _unreadable(column: str) -> None:
            log.warning(
                "ignoring unreadable %s %r for %s (expected YYYY-MM-DD)",
                column,
                _cell(column),
                label,
            )

        def _opt_date(column: str) -> dt.date | None:
            text = _cell(column).strip()
            if not text:
                return None
            try:
                return dt.date.fromisoformat(text)
            except ValueError:
                _unreadable(column)
                return None

        def _opt_dt(column: str) -> dt.datetime | None:
            text = _cell(column).strip()
            if not text:
                return None
            try:
                parsed = dt.datetime.fromisoformat(text)
            except ValueError:
                _unreadable(column)
                return None
            # A hand-edited naive value compares against the (aware) cooldown
            # cutoff; treat it as UTC so the comparison never raises.
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            return parsed

        source = _cell("Source").strip() or "unknown"
        canonical, board = split_source(source)
        return cls(
            # The validator normalizes spelling (e.g. `ruled_out` -> `ruled-out`).
            # A blank/missing cell stays blank — never relabelled to a default.
            status=_cell("Status"),
            notes=_cell("Notes"),
            company=_cell("Company"),
            location=_cell("Location"),
            # Hand-entered strings pass through verbatim.
            remote=_cell("Remote"),
            role=_cell("Role").strip() or "(unknown)",
            fit=parse_fit_cell(_cell("Fit"), company=_cell("Company") or "unknown"),
            comp=_cell("Comp"),
            date_found=_opt_date("Date Found") or dt.date.today(),  # noqa: DTZ011
            date_applied=_opt_date("Date Applied"),
            date_verified=_opt_date("Date Verified"),
            date_closed=_opt_date("Date Closed"),
            date_enriched=_opt_dt("Date Enriched"),
            url=_cell("Link"),
            source=source,
            source_canonical=canonical,
            source_board=board,
        )


@runtime_checkable
class Source(Protocol):
    """Protocol for a scraper source callable.

    ``SCRAPERS: dict[str, Source]`` (in ``scraper/sources/__init__.py``) is the
    explicit dispatch dict.

    The callable receives a ``ScrapeContext`` carrying the validated
    ``JobSearchPlugin`` model plus the run's known-URL dedup set; sources read
    their transport/role knobs off ``ctx.plugin``. Adapters emit wire-format
    dicts; ``rows._enriched_from_scraped`` performs the one dict -> model
    validation step downstream.
    """

    def __call__(self, ctx: ScrapeContext) -> list[dict[str, Any]]: ...


__all__ = [
    "ENRICH_ELIGIBLE_STATUSES",
    "ENRICH_SKIP_STATUSES",
    "EnrichedJob",
    "JOBS_DEFAULT_STATUS",
    "JOBS_RECOMMENDED_STATUSES",
    "NonEmptyStr",
    "NormalizedJob",
    "RawScrapedJob",
    "Source",
]
