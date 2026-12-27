"""Read the wehoop-wbb-raw tree — from a sibling checkout OR over HTTP.

The Python producer prefers the sibling checkout on disk (sdv-build-data
convention), but the raw repo is ~58GB — far beyond any CI runner — so
``raw_root`` may instead be the ``raw.githubusercontent.com`` base URL
(exactly what the R pipeline always read). Game payloads live at
``{raw_root}/wbb/json/final/{game_id}.json``; the per-season schedule at
``{raw_root}/wbb/schedules/parquet/wbb_schedule_{season}.parquet``.

HTTP mode details: per-game/per-entity JSON is cached under
``$WEHOOP_WBB_CACHE`` (default ``.wbb_raw_cache``, gitignored) so the 11
dataset builds don't re-fetch the same payloads; the season schedule is
fetched fresh every call (its ``game_json``/status flags change daily);
directory listings use the GitHub contents API (PAT-aware via
``GITHUB_PAT``/``GH_TOKEN``), mirroring the R scripts' ``list_*_ids`` —
including their 1000-entries-per-directory API cap (no pagination).
"""

from __future__ import annotations

import io
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import polars as pl

from wbb_data_build import raw_git
from wbb_data_build._logging import get_logger
from wbb_data_build.config import RAW_ROOT_ENV

log = get_logger()

# Directory listings use the git trees API: the contents API returns at most 1,000
# entries, which capped player_season_stats 2027 at 858 of 5,803 athletes (2026-11-10).
_RAW_TREES_API = "https://api.github.com/repos/sportsdataverse/wehoop-wbb-raw/git/trees/main:"


def build_workers() -> int:
    """Thread-pool size for the per-game/per-entity read+reshape fan-out.

    The reads are I/O-bound (HTTP over raw.githubusercontent, or disk), so a
    thread pool overlaps them -- the dominant cost of an HTTP-mode CI build.
    Tunable via ``WEHOOP_WBB_BUILD_WORKERS`` (default 16).
    """
    try:
        return max(1, int(os.environ.get("WEHOOP_WBB_BUILD_WORKERS", "16")))
    except ValueError:
        return 16


def parallel_map(fn, items):
    """Map ``fn`` over ``items`` with a thread pool; results in INPUT order.

    Input-order results keep the downstream ``concat`` (+ its stable sort)
    byte-identical to the sequential build -- parallelism is a pure speedup.
    """
    items = list(items)
    raw_git.expect(items)
    if len(items) <= 1:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=min(build_workers(), len(items))) as ex:
        return list(ex.map(fn, items))


def _resolve_root(explicit: str | Path | None) -> Path | str:
    """Resolve the wehoop-wbb-raw root (arg > env): a local Path or a base URL."""
    val = explicit or os.environ.get(RAW_ROOT_ENV)
    if not val:
        raise RuntimeError(
            f"set {RAW_ROOT_ENV} to the wehoop-wbb-raw checkout root or its "
            f"raw.githubusercontent base URL, or pass raw_root="
        )
    if isinstance(val, str) and val.startswith(("http://", "https://")):
        return val.rstrip("/")
    return Path(val)


def raw_root(explicit: str | Path | None = None) -> Path | str:
    """Resolve the wehoop-wbb-raw root (arg > env): a local Path or a base URL."""
    return _resolve_root(explicit)


#: Statuses worth retrying: throttling + transient server errors. A 404 is a
#: genuinely-missing file and stays an immediate ``None``; a rate-limit 403 (below) retries too.
_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
_RETRY_ATTEMPTS = 5
#: ``Retry-After`` is honoured up to this many seconds, so a hostile or odd header cannot stall a run.
_RETRY_AFTER_CAP = 120.0
#: A throttled API read (429, a rate-limit 403) may go on past :data:`_RETRY_ATTEMPTS`, up to this many
#: attempts. A raw file goes to git instead (raw_git).
#: raw.githubusercontent throttles single reads while the others pass: 1 to 2 of 2,622 games got five 429s in
#: a row on 2026-12-24, and each run failed the season.
_THROTTLE_ATTEMPTS = 10
#: Longest backoff between attempts when the server names no longer wait.
_BACKOFF_CAP = 60.0
#: Extra throttled attempts one process may spend, so an address that is refused outright still fails in minutes.
_THROTTLE_EXTRA_BUDGET = 200
_throttle_lock = threading.Lock()
_throttle_extra_used = 0


class RawFetchError(OSError):
    """A raw fetch that FAILED (retries exhausted, or a non-404 refusal): the answer is unknown.

    Distinct from ``None`` (a 404, the file is not there): a failed fetch must never be read as
    a missing game or an unlisted season.
    """


def _is_rate_limit_403(resp) -> bool:
    if resp.status_code != 403:
        return False
    h = resp.headers
    if h.get("Retry-After") or str(h.get("X-RateLimit-Remaining", "")) == "0":
        return True
    return "rate limit" in (resp.text or "")[:500].lower()


def _take_throttle_extra() -> bool:
    """Spend one extra throttled attempt from the process budget; False when it is used up."""
    global _throttle_extra_used
    with _throttle_lock:
        if _throttle_extra_used >= _THROTTLE_EXTRA_BUDGET:
            return False
        _throttle_extra_used += 1
        return True


def _http_get_bytes(url: str) -> bytes | None:
    """GET ``url`` -> bytes; ``None`` only for a 404; ``RawFetchError`` when the fetch failed.

    Throttling is NOT absence: a bulk backfill at 16 workers gets 429s from
    raw.githubusercontent, and the original any-non-200 -> ``None`` treated
    those as "game does not exist" -- the 2003:2013 re-extraction silently
    compiled 2012/2013 to ~40 games each. A ``requests.RequestException`` (reset, truncated
    body), 429, 5xx and a rate-limit 403 retry with exponential backoff (``Retry-After``
    honoured, capped at :data:`_RETRY_AFTER_CAP`), jittered so 16 throttled workers do not all
    come back at once. A throttled read gets up to :data:`_THROTTLE_ATTEMPTS` attempts while the
    process has :data:`_THROTTLE_EXTRA_BUDGET` left; everything else gets :data:`_RETRY_ATTEMPTS`.
    A raw.githubusercontent.com file whose :data:`_RETRY_ATTEMPTS` run out is read with git instead
    (:mod:`wbb_data_build.raw_git`), throttled or not, and after a few such files so is every later one in
    this process. When git fails too, when any other URL's attempts run out, or on any other non-200 (401, a plain 403), it raises
    :class:`RawFetchError` instead of returning ``None``.
    """
    import random
    import time

    import requests

    if raw_git.refused(url):
        return _read_with_git(url, "raw.githubusercontent.com refused earlier files")
    headers: dict[str, str] = {}
    pat = os.environ.get("GITHUB_PAT") or os.environ.get("GH_TOKEN")
    if pat and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"token {pat}"
    status: object = "request-error"
    has_git = raw_git.handles(url)  # git is quicker than the extra throttled attempts
    for attempt in range(_THROTTLE_ATTEMPTS):
        resp = None
        throttled = False
        try:
            resp = requests.get(url, headers=headers, timeout=60)
        except requests.RequestException as exc:
            status = type(exc).__name__
        if resp is not None:
            status = resp.status_code
            if resp.status_code == 200:
                return resp.content
            if resp.status_code == 404:
                return None  # genuinely absent, not transient
            throttled = resp.status_code == 429 or _is_rate_limit_403(resp)
            if not throttled and resp.status_code not in _RETRY_STATUSES:
                raise RawFetchError(f"GET {url}: HTTP {resp.status_code}")
        done = attempt + 1
        if done == _THROTTLE_ATTEMPTS or (
            done >= _RETRY_ATTEMPTS and (has_git or not (throttled and _take_throttle_extra()))
        ):
            break
        retry_after = 0.0
        if resp is not None:
            try:
                retry_after = min(float(resp.headers.get("Retry-After", 0)), _RETRY_AFTER_CAP)
            except (TypeError, ValueError):
                retry_after = 0.0
        backoff = min(_BACKOFF_CAP, 2.0 * (2**attempt)) * random.uniform(1.0, 1.5)
        time.sleep(max(retry_after, backoff))
    log.warning("GET %s failed after %d attempts (last: %s)", url, done, status)
    if has_git:
        raw_git.note_refusal()
        return _read_with_git(url, f"{status} after {done} attempts")
    raise RawFetchError(f"GET {url}: failed after {done} attempts (last: {status})")


def _read_with_git(url: str, why: str) -> bytes | None:
    """``url`` through git, ``None`` only for an absent file; :class:`RawFetchError` when git fails too."""
    try:
        return raw_git.read(url)
    except raw_git.GitReadError as e:
        raise RawFetchError(f"{url}: {why}, and {e}") from e


def _cache_root() -> Path:
    return Path(os.environ.get("WEHOOP_WBB_CACHE", ".wbb_raw_cache"))


def _read_season_schedule(season: int, root: Path | str) -> pl.DataFrame | None:
    """The raw season schedule frame, from disk or fetched fresh over HTTP."""
    rel = f"wbb/schedules/parquet/wbb_schedule_{season}.parquet"
    if isinstance(root, Path):
        f = root / rel
        if not f.exists():
            return None
        source: Path | io.BytesIO = f
    else:
        body = _http_get_bytes(f"{root}/{rel}")
        if body is None:
            return None
        source = io.BytesIO(body)
    try:
        return pl.read_parquet(source)
    except Exception as exc:  # noqa: BLE001 - corrupt file or a non-parquet 200 body
        raise RawFetchError(f"season {season}: the raw schedule at {root}/{rel} is not readable parquet: {exc}") from exc


def season_schedule(season: int, *, raw_root: str | Path | None = None) -> pl.DataFrame | None:
    """The raw season schedule frame, whichever kind of root is configured.

    Public counterpart to the private reader, so callers outside this module
    never have to know whether ``raw_root`` is a local checkout or the raw
    HTTP root -- joining a URL with ``Path.__truediv__`` raises TypeError, and
    that is exactly how the schedules builder broke.
    """
    return _read_season_schedule(season, _resolve_root(raw_root))


#: An empty ``game_json`` listing is only plausible (an off-season date) when no listed game started
#: more than this many hours ago; a mid-season outage that flips every ``game_json`` to False is not.
EMPTY_GRACE_HOURS = 36


def _completed_filter(df: pl.DataFrame) -> pl.Expr | None:
    """The "completed game" predicate: the Boolean column, else the ``status_type_name`` fallback.

    ``None`` when the schedule carries neither column.
    """
    if "status_type_completed" in df.columns:
        return pl.col("status_type_completed") == True  # noqa: E712
    if "status_type_name" in df.columns:
        return (
            pl.col("status_type_name")
            .str.to_uppercase()
            .str.contains("POSTPONED|CANCEL|SUSPENDED|FORFEIT")
            .fill_null(False)
            == False  # noqa: E712
        )
    return None


def _empty_listing_is_plausible(df: pl.DataFrame, now: datetime | None = None) -> bool:
    """True when a schedule that lists no ``game_json`` game can be an off-season date.

    Plausible when the schedule has no completed game, or no COMPLETED game started more than
    :data:`EMPTY_GRACE_HOURS` ago. Only completed games count: an old game that never finished
    (cancelled, postponed) must not turn an early-season day into a failure. A missing or
    unparseable start counts as started, so an outage in January never reads like October.
    """
    done = _completed_filter(df)
    if done is None or df.filter(done).height == 0:
        return True
    df = df.filter(done)
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(hours=EMPTY_GRACE_HOURS)
    if "start_date" not in df.columns:
        return False
    # ISO 8601 UTC with or without seconds; anything else stays null and counts as started.
    raw = pl.col("start_date").cast(pl.String)
    start = pl.coalesce(
        raw.str.to_datetime("%Y-%m-%dT%H:%MZ", time_zone="UTC", strict=False),
        raw.str.to_datetime("%Y-%m-%dT%H:%M:%SZ", time_zone="UTC", strict=False),
        raw.str.to_datetime("%Y-%m-%dT%H:%M:%S%.fZ", time_zone="UTC", strict=False),
    )
    return not df.select((start.is_null() | (start < pl.lit(cutoff))).any()).item()


def schedule_listing(
    season: int, *, raw_root: str | Path | None = None, now: datetime | None = None
) -> tuple[list[int] | None, bool]:
    """``(ids, empty_ok)``: the ``game_json`` game ids, or ``None``, and whether an empty list is plausible.

    ``ids`` is ``None`` when the schedule is absent or its fetch failed (never an off-season date).
    ``empty_ok`` is True only for ``ids == []`` on a schedule that passes
    :func:`_empty_listing_is_plausible`.
    """
    df = _read_season_schedule(season, _resolve_root(raw_root))
    if df is None:
        return None, False
    ids = df.filter(pl.col("game_json") == True).get_column("game_id").cast(pl.Int64).to_list()  # noqa: E712
    return ids, (not ids) and _empty_listing_is_plausible(df, now)


def listed_game_ids(season: int, *, raw_root: str | Path | None = None) -> list[int] | None:
    """Game ids for ``season`` that have a final.json, or ``None`` if the schedule could not be read.

    ``None`` (the schedule file is absent, or a 404) is distinct from ``[]`` (the schedule loaded and
    lists no ``game_json`` game): the build fails the first, and excuses the second only under
    ``allow_empty`` and :func:`schedule_listing`'s plausibility rule.
    """
    return schedule_listing(season, raw_root=raw_root)[0]


def _require_schedule(season: int, raw_root: str | Path | None) -> pl.DataFrame:
    root = _resolve_root(raw_root)
    df = _read_season_schedule(season, root)
    if df is None:
        raise RawFetchError(f"season {season}: the raw schedule is missing or unreadable at {root}")
    return df


def season_game_ids(season: int, *, raw_root: str | Path | None = None) -> list[int]:
    """Game ids for ``season`` that have a final.json (R: ``game_json == TRUE``).

    Raises:
        RawFetchError: The schedule is missing (a 404 included) or unreadable; never ``[]``.
    """
    df = _require_schedule(season, raw_root)
    return df.filter(pl.col("game_json") == True).get_column("game_id").cast(pl.Int64).to_list()  # noqa: E712


def season_completed_game_ids(season: int, *, raw_root: str | Path | None = None) -> list[str]:
    """Completed-game ids for ``season`` (R ``list_game_ids`` in scripts 08/09).

    Unlike :func:`season_game_ids` this does NOT require ``game_json`` -- it
    filters to completed games (``status_type_completed`` truthy, with the
    ``status_type_name`` regex fallback) and returns ids as strings, matching
    the R producer's ``as.character(unique(game_id))``.

    Raises:
        RawFetchError: The schedule is missing (a 404 included) or unreadable; never ``[]``.
    """
    df = _require_schedule(season, raw_root)
    if "game_id" not in df.columns:
        return []
    done = _completed_filter(df)
    if done is not None:
        df = df.filter(done)
    ids = df.get_column("game_id").cast(pl.Int64).cast(pl.Utf8).unique(maintain_order=True)
    return [i for i in ids.to_list() if i]


def season_dir_ids(subdir: str, season: int, *, raw_root: str | Path | None = None) -> list[int]:
    """Numeric ids of the per-entity JSONs under ``wbb/{subdir}/json/{season}``.

    Alphabetical by file NAME, numeric names only (the R scripts' order). HTTP mode
    lists via the git trees API (up to 100k entries), never the contents API, which
    silently stops at 1,000.
    """
    root = _resolve_root(raw_root)
    if isinstance(root, Path):
        d = root / "wbb" / subdir / "json" / str(season)
        if not d.is_dir():
            return []
        names = sorted(f.stem for f in d.glob("*.json"))
        return [int(n) for n in names if n.isdigit()]
    body = _http_get_bytes(f"{_RAW_TREES_API}wbb/{subdir}/json/{season}")
    if body is None:
        return []  # a 404: the directory is not there
    try:
        listing = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RawFetchError(f"git tree listing of wbb/{subdir}/json/{season} is not JSON") from exc
    if not isinstance(listing, dict) or not isinstance(listing.get("tree"), list):
        raise RawFetchError(f"git tree listing of wbb/{subdir}/json/{season} has no tree")
    if listing.get("truncated"):
        raise RuntimeError(f"git tree listing of wbb/{subdir}/json/{season} is truncated")
    stems = sorted(
        str(entry.get("path", "")).removesuffix(".json")
        for entry in listing["tree"]
        if str(entry.get("path", "")).endswith(".json")
    )
    return [int(s) for s in stems if s.isdigit()]


def read_final(
    game_id: int | str,
    *,
    raw_root: str | Path | None = None,
    subdir: str = "json/final",
) -> dict | None:
    """Read one game's raw JSON; ``None`` if absent/malformed (R tryCatch parity).

    ``subdir`` selects the raw subtree under ``wbb/`` -- ``"json/final"``
    (default), ``"game_rosters/json"``, ``"officials/json"``, or the
    season-scoped ``"team_rosters/json/{season}"`` / ``"standings/json"``
    forms. HTTP mode caches each payload under ``$WEHOOP_WBB_CACHE``.
    """
    root = _resolve_root(raw_root)
    rel = f"wbb/{subdir}/{game_id}.json"
    if isinstance(root, Path):
        f = root / rel
        if not f.exists():
            return None
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
    cached = _cache_root() / rel
    if cached.exists():
        try:
            return json.loads(cached.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
    body = _http_get_bytes(f"{root}/{rel}")
    if body is None:
        return None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    try:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    except OSError:
        pass  # cache is best-effort; the payload is already in hand
    return payload
