"""Per-season build driver -- polars port of the R ``wbb_<dataset>_games(y)`` loop.

Enumerate season game-ids -> read each final.json -> reshape (delegating to
the sdv-py producer) -> drift-safe union -> write -> (opt) publish.

Fail loudly: a game whose reshape raises, or whose listed payload cannot be read, fails the whole season
(:class:`SeasonBuildError`, before anything is written or published), and so
does a season whose games all reshape to nothing. The R tryCatch parity used to
log the failure and drop the game, so a season shipped with games missing and a
keyword the locked sdv-py did not know (``TypeError`` on every game) ran green
as "0 games reshaped; nothing written". A schedule that lists no games at all
(an off-season date) is an error too unless the caller passes ``allow_empty``; a
schedule that cannot be read at all is always an error.
"""

from __future__ import annotations

import time
from pathlib import Path

import polars as pl

from wbb_data_build import ingest, io, publish, reshapers
from wbb_data_build._logging import get_logger
from wbb_data_build.config import FIRST_SEASON, REGISTRY

log = get_logger()

# Non-TTY runs (CI) get a heartbeat line every N games instead of a tqdm bar.
_PROGRESS_EVERY = 250

#: How many failed game ids the error message names before it summarises.
_SHOW_FAILED = 10


class SeasonBuildError(RuntimeError):
    """A per-game season build that must not be written: a game failed, or nothing was built."""


def build_season(
    dataset: str,
    season: int,
    *,
    base: str | Path = "wbb",
    raw_root: str | Path | None = None,
    publish_release: bool = False,
    dry_run: bool = False,
    allow_empty: bool = False,
    allow_blank_second_chance: bool = False,
    skip_games: frozenset[int] = frozenset(),
) -> pl.DataFrame:
    """Build one dataset/season from the raw checkout: reshape, union, write, (opt) publish.

    Args:
        dataset: Key into ``config.REGISTRY`` (e.g. ``"team_box"``).
        season: Season year to build.
        base: Output root directory for ``io.write_dataset``.
        raw_root: Sibling ``wehoop-wbb-raw`` checkout root (arg > ``WEHOOP_WBB_RAW_ROOT`` env).
        publish_release: If True, upload the written files via ``publish.publish_dataset``.
        dry_run: If True, run the publish step in dry-run mode (no ``gh`` calls).
        allow_empty: If True, a per-game dataset whose season schedule lists no
            games (an off-season date) returns an empty frame instead of raising.
            It never excuses a failed game or a season whose listed games all
            reshape to nothing.
        allow_blank_second_chance: team_box / player_box -- build without the season's built pbp under
            ``base``, second-chance columns blank, instead of failing (a comparison, never a release).
        skip_games: Game ids a caller explicitly lets fail (a permanently bad payload that would
            otherwise block its season every day). Off by default; each id that is skipped is
            logged. Only a listed game that failed or is unreadable can be skipped.

    Returns:
        pl.DataFrame: The built season frame, or an empty frame (season-level
        builders with no rows; a per-game dataset with no listed games under
        ``allow_empty``).

    Raises:
        SeasonBuildError: A box whose games have plays was built without their pbp
            (:func:`_check_plays_built`). The season schedule could not be read (whatever
            ``allow_empty`` says); a per-game dataset had a listed game whose
            payload was absent or unreadable, or whose reshape raised; it listed
            games but reshaped none of them; or (without ``allow_empty``) the
            schedule loaded and listed no games. Nothing is written or published.

    Example:
        Quick start::

            from wbb_data_build.build import build_season
            df = build_season("team_box", 2025)
            print(df.shape)
    """
    if allow_blank_second_chance and publish_release:
        raise ValueError("allow_blank_second_chance builds boxes to compare, not to publish")
    spec = REGISTRY[dataset]
    floor = FIRST_SEASON.get(dataset)
    if floor is not None and season < floor:
        raise ValueError(f"{dataset} {season}: below the {floor} floor (config.FIRST_SEASON)")
    if dataset not in reshapers.SEASON_BUILDERS and spec.reshaper not in reshapers.RESHAPERS:
        # Every registry entry has a builder today; this guards a future entry
        # added to config.REGISTRY before its builder lands.
        raise NotImplementedError(f"{dataset}: no builder registered (still built by R)")
    # The crosswalks read LIVE ESPN/Fox/Torvik, never the raw repo -- resolving
    # the raw root for them would make the build fail on a machine with no
    # wehoop-wbb-raw checkout, for an input they never open.
    root = None if dataset in reshapers.NO_RAW_INPUT else ingest.raw_root(raw_root)
    started = time.monotonic()
    mode = "http" if isinstance(root, str) else "disk"
    if dataset in reshapers.SEASON_BUILDERS:
        # Season-level datasets (schedules/shots/...) build from the raw season
        # tree and/or already-built parquets -- no per-game loop.
        log.info("%s %s: season-level build starting (raw=%s via %s)", dataset, season, root, mode)
        out = reshapers.SEASON_BUILDERS[dataset](season, raw_root=root, base=Path(base))
        if out.height == 0:
            log.warning(
                "%s %s: season-level build produced 0 rows; nothing written", dataset, season
            )
            return out
        io.write_dataset(out, spec, season, base=base)
        if publish_release or dry_run:
            publish.publish_dataset(spec, season, base=base, dry_run=dry_run)
        log.info(
            "%s %s: done -- %d rows in %.1fs",
            dataset,
            season,
            out.height,
            time.monotonic() - started,
        )
        return out
    try:
        game_ids, empty_ok = ingest.schedule_listing(season, raw_root=root)
    except ingest.RawFetchError as exc:
        raise SeasonBuildError(
            f"{dataset} {season}: the season schedule fetch failed: {exc}; nothing built"
        ) from exc
    if game_ids is None:
        # Absent or unreadable (a 429/5xx past the retries) is not an off-season date:
        # allow_empty never excuses it, or the daily would run green on yesterday's tree.
        raise SeasonBuildError(
            f"{dataset} {season}: the season schedule could not be read from {root}; nothing built"
        )
    if not game_ids:
        if not allow_empty:
            raise SeasonBuildError(
                f"{dataset} {season}: no game_json games in the season schedule; nothing built "
                "(pass --allow-empty for an off-season date)"
            )
        if not empty_ok:
            # The schedule loaded but a COMPLETED game started more than EMPTY_GRACE_HOURS ago (or its
            # start is unknown): a mid-season scraper outage, not October.
            raise SeasonBuildError(
                f"{dataset} {season}: no game_json games although the schedule has a completed game that "
                f"started over {ingest.EMPTY_GRACE_HOURS} h ago; looks like a scraper outage, not an "
                "off-season date; nothing built"
            )
        log.warning(
            "%s %s: no game_json games in the season schedule; nothing built", dataset, season
        )
        return pl.DataFrame()
    log.info(
        "%s %s: per-game build starting -- %d games (raw=%s via %s)",
        dataset,
        season,
        len(game_ids),
        root,
        mode,
    )
    reshape = reshapers.RESHAPERS[spec.reshaper]
    frames: list[pl.DataFrame] = []
    missing: list[int] = []
    failed: list[tuple[int, str]] = []
    with_plays: list[int] = []  # games whose payload holds plays

    def _read_reshape(gid: int):
        try:
            final = ingest.read_final(gid, raw_root=root)
        except ingest.RawFetchError as e:
            return ("failed", None, gid, repr(e))
        if final is None:
            return ("missing", None, gid, None)
        if isinstance(final, dict) and final.get("plays"):
            # by the id the box rows carry, the payload's own
            with_plays.append(int((final.get("header") or {}).get("id") or gid))
        try:
            frame = reshape(final, season=season, game_id=gid)
        except Exception as e:  # noqa: BLE001 - collected, then the season fails below
            log.error("%s %s: reshape failed for game %s: %r", dataset, season, gid, e)
            return ("failed", None, gid, repr(e))
        return ("ok", frame if (frame is not None and frame.height) else None, gid, None)

    # Fan the per-game reads+reshapes out over a thread pool -- the reads are
    # I/O-bound (HTTP in CI), so this is the difference between a minutes-long
    # and a tens-of-minutes-long season. Results come back in game_ids order,
    # so the concat + stable sort below stay byte-identical to the serial build.
    for n, (status, frame, gid, err) in enumerate(
        ingest.parallel_map(_read_reshape, game_ids), start=1
    ):
        if status == "missing":
            missing.append(gid)
        elif status == "failed":
            failed.append((gid, err))
        elif frame is not None:
            frames.append(frame)
        if n % _PROGRESS_EVERY == 0:
            log.info("%s %s: %d/%d games collected", dataset, season, n, len(game_ids))
    if missing:
        # A game the schedule lists (game_json) whose payload is absent, truncated or
        # past the HTTP retries: the season would ship without it, so it fails too.
        shown = ", ".join(str(g) for g in missing[:_SHOW_FAILED])
        more = f" and {len(missing) - _SHOW_FAILED} more" if len(missing) > _SHOW_FAILED else ""
        failed.extend((g, "payload absent or unreadable") for g in missing)
        log.error(
            "%s %s: %d/%d listed games had no readable payload: %s%s",
            dataset,
            season,
            len(missing),
            len(game_ids),
            shown,
            more,
        )
    if skip_games and failed:
        for g, e in failed:
            if g in skip_games:
                log.warning(
                    "%s %s: game %s skipped by request (%s); the season ships without it",
                    dataset,
                    season,
                    g,
                    e,
                )
        failed = [(g, e) for g, e in failed if g not in skip_games]
    if failed:
        shown = ", ".join(f"{g} ({e})" for g, e in failed[:_SHOW_FAILED])
        more = f" and {len(failed) - _SHOW_FAILED} more" if len(failed) > _SHOW_FAILED else ""
        raise SeasonBuildError(
            f"{dataset} {season}: {len(failed)}/{len(game_ids)} games failed (reshape error or unreadable payload); "
            f"nothing written: {shown}{more}"
        )
    if not frames:
        raise SeasonBuildError(
            f"{dataset} {season}: 0 of {len(game_ids)} listed games reshaped to any rows; "
            "nothing written"
        )
    out = pl.concat(frames, how="diagonal_relaxed")
    # R: every per-game season compile is arrange(desc(game_date)) before
    # write/publish (stable, NA last).
    if "game_date" in out.columns:
        out = out.sort("game_date", descending=True, nulls_last=True, maintain_order=True)
    if spec.reshaper in ("team_box", "player_box") and not allow_blank_second_chance:
        _check_plays_built(dataset, season, out, with_plays, base)
    if spec.reshaper in reshapers.SEASON_POSTPROCESS:
        out = reshapers.SEASON_POSTPROCESS[spec.reshaper](out, base=base)
    io.write_dataset(out, spec, season, base=base)
    if publish_release or dry_run:
        publish.publish_dataset(spec, season, base=base, dry_run=dry_run)
    log.info(
        "%s %s: done -- %d rows from %d/%d games in %.1fs",
        dataset,
        season,
        out.height,
        len(frames),
        len(game_ids),
        time.monotonic() - started,
    )
    return out


def _check_plays_built(
    dataset: str, season: int, out: pl.DataFrame, with_plays: list[int], base: str | Path
) -> None:
    """Fail a box whose second-chance columns would come out blank for want of the season's built pbp.

    The columns are counted from ``base``'s pbp. A box none of whose games have plays (NBA 1994-2001, men's
    college 2004 and 2005) passes. So does one with up to half of its games with plays missing from the built
    pbp (NBA 2003 has five with a handful of plays, which the pbp leaves out): the count warns about those.
    """
    ids = pl.col("game_id").cast(pl.Int64)
    games = set(out.select(ids).to_series()) & set(with_plays)
    if not games:
        return
    path = Path(base) / "pbp" / "parquet" / f"play_by_play_{season}.parquet"
    seasons = (
        out["season"].drop_nulls().unique().sort().to_list() if "season" in out.columns else []
    )
    if [int(s) for s in seasons] != [season]:
        why = f"the payloads name season(s) {seasons}"
    elif not path.is_file():
        why = f"no built pbp at {path}"
    else:
        built = set(pl.read_parquet(path, columns=["game_id"]).select(ids).to_series())
        if 2 * len(games - built) <= len(games):
            return
        why = f"{len(games - built)} of them are not in the built pbp at {path}"
    raise SeasonBuildError(
        f"{dataset} {season}: {len(games)} game(s) have plays, but {why}: the second-chance columns would be "
        "blank. Build pbp into the same --base first; nothing written"
    )
