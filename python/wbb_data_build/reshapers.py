"""Per-dataset reshapers -- each takes one game's final.json + returns a frame.

Every reshaper delegates the actual reshape to a ``sportsdataverse.wbb``
producer (shared with WNBA later); this module is just the registry +
per-game glue. Signature contract: ``(final, *, season, game_id) -> pl.DataFrame``.
"""

from __future__ import annotations

import os
from pathlib import Path

import polars as pl
from sportsdataverse._espn_basketball_pbp import enrich_release_pbp
from sportsdataverse.nba.nba_second_chance import (
    player_second_chance_box,
    second_chance_plays,
    team_second_chance_box,
)
from sportsdataverse.wbb import (
    helper_wbb_play_by_play,
    helper_wbb_player_box,
    helper_wbb_schedule,
    helper_wbb_team_box,
)

from wbb_data_build._logging import get_logger

log = get_logger()


def team_box_reshaper(final: dict, *, season: int, game_id: int) -> pl.DataFrame:
    return helper_wbb_team_box(final)


#: Columns the win-probability join contributes to pbp.
WP_COLUMNS = ("espn_home_wp", "espn_away_wp", "espn_tie_percentage")

_WP_SCHEMA = {
    "playId": pl.Utf8,
    "homeWinPercentage": pl.Float64,
    "tiePercentage": pl.Float64,
}


def wp_frame(final: dict) -> pl.DataFrame:
    """ESPN's ``winprobability`` section as a frame; empty when absent.

    The section is a list in most payloads and a dict in a few (the sdv-py raw
    schema declares it as a ``list|dict`` union for that reason), so anything
    that is not a non-empty list yields the zero-row frame.
    """
    rows = final.get("winprobability")
    if not isinstance(rows, list) or not rows:
        return pl.DataFrame(schema=_WP_SCHEMA)
    return pl.DataFrame(
        [
            {
                "playId": None if r.get("playId") is None else str(r.get("playId")),
                "homeWinPercentage": r.get("homeWinPercentage"),
                "tiePercentage": r.get("tiePercentage"),
            }
            for r in rows
            if isinstance(r, dict)
        ],
        schema=_WP_SCHEMA,
    )


def join_win_probability(plays: pl.DataFrame, wp: pl.DataFrame) -> pl.DataFrame:
    """Left-join ESPN's win probability onto the plays frame.

    ``away = 1 - home - tie``. Row count of ``plays`` is invariant across the
    join; games with no section get nulls, not zeros, because a 0.0 win
    probability is a claim and a null is an absence.

    ESPN sends ``playId`` as a JSON string while ``plays.id`` is Int64. The
    cast happens here, once, and both sides are asserted equal before joining:
    a dtype mismatch matches nothing and produces an all-null column that reads
    exactly like "ESPN published no win probability for this game".
    """
    out = plays.with_columns(pl.col("id").cast(pl.Int64))
    nulls = [pl.lit(None, dtype=pl.Float64).alias(c) for c in WP_COLUMNS]
    if wp.is_empty():
        return out.with_columns(nulls)

    right = (
        wp.with_columns(pl.col("playId").cast(pl.Int64, strict=False))
        .drop_nulls("playId")
        .unique(subset=["playId"], keep="first", maintain_order=True)
        .select(
            pl.col("playId").alias("id"),
            pl.col("homeWinPercentage").cast(pl.Float64).alias("espn_home_wp"),
            pl.col("tiePercentage").cast(pl.Float64).alias("espn_tie_percentage"),
        )
        .with_columns(
            (1.0 - pl.col("espn_home_wp") - pl.col("espn_tie_percentage")).alias("espn_away_wp")
        )
    )
    if right.is_empty():
        return out.with_columns(nulls)

    assert out.schema["id"] == right.schema["id"], (
        f"join-key dtype mismatch: plays.id={out.schema['id']}, wp.id={right.schema['id']}"
    )
    before = out.height
    out = out.join(right, on="id", how="left", maintain_order="left")
    assert out.height == before, f"win-probability join changed row count: {before} -> {out.height}"
    return out


#: Environment switch for the basketball pbp event order: sdv-py's ESPN order repairs at the pbp call
#: site. On by default (unset or empty), so the scheduled daily build and a full rebuild write the same
#: order; ``SDV_PBP_EVENT_ORDER=0`` (or ``false`` / ``no`` / ``off``) keeps ESPN's array order.
EVENT_ORDER_ENV = "SDV_PBP_EVENT_ORDER"
#: The values (stripped, lower-cased) that turn it off; anything else, unset or empty included, is on.
EVENT_ORDER_OFF_VALUES = frozenset({"0", "false", "no", "off"})


def event_order_enabled() -> bool:
    """False only when ``SDV_PBP_EVENT_ORDER`` is ``0`` / ``false`` / ``no`` / ``off`` (any case).

    Unset or empty is on. Read at call time, so a test can set it.
    """
    return os.environ.get(EVENT_ORDER_ENV, "").strip().lower() not in EVENT_ORDER_OFF_VALUES


def pbp_reshaper(final: dict, *, season: int, game_id: int) -> pl.DataFrame:
    # order_repairs (sdv-py #1482), on unless SDV_PBP_EVENT_ORDER=0: R1/R2 event-order repairs on
    # rebuilt-score games, plus the order_index / order_source / order_repair columns. The rows come
    # back in the repaired order; game_play_number stays ESPN's array position. wp_enrich publishes
    # this order (sdv-py #1493). With SDV_PBP_EVENT_ORDER=0 the call is the pre-switch one.
    if event_order_enabled():
        pbp = helper_wbb_play_by_play(final, order_repairs=True)
    else:
        pbp = helper_wbb_play_by_play(final)
    if pbp.is_empty():
        return pbp
    pbp = join_win_probability(pbp, wp_frame(final))
    # names, labeled actor roles, shot_distance and the play-text descriptor flags (sdv-py #1524)
    return enrich_release_pbp(pbp, final)


def player_box_reshaper(final: dict, *, season: int, game_id: int) -> pl.DataFrame:
    return helper_wbb_player_box(final)


RESHAPERS: dict = {
    "team_box": team_box_reshaper,
    "pbp": pbp_reshaper,
    "player_box": player_box_reshaper,
}

# --- season-level builders (no per-game loop) --------------------------------
# Signature contract: (season, *, raw_root, base) -> pl.DataFrame. Each reads
# the raw season tree and/or the already-built parquets under ``base``.

_SHOTS_COLS = (
    "game_id",
    "season",
    "period_number",
    "clock_display_value",
    "team_id",
    "athlete_id_1",
    "athlete_id_2",
    "type_id",
    "type_text",
    "scoring_play",
    "score_value",
    "coordinate_x",
    "coordinate_y",
    "coordinate_x_raw",
    "coordinate_y_raw",
    # additive name/team columns (2026-07: usable without a second lookup)
    "athlete_name_1",
    "athlete_name_2",
    "team_name",
    "team_mascot",
    "team_abbrev",
)


def shots_from_pbp(pbp: pl.DataFrame) -> pl.DataFrame:
    """R espn_wbb_01 shots block: filter shooting plays, project the shot cols."""
    if pbp.is_empty():
        return pl.DataFrame()
    out = pbp.filter(pl.col("shooting_play") == True)  # noqa: E712
    # shooter's team name/mascot/abbrev from the play's own home/away columns
    team_cols = {
        "team_name": ("home_team_name", "away_team_name"),
        "team_mascot": ("home_team_mascot", "away_team_mascot"),
        "team_abbrev": ("home_team_abbrev", "away_team_abbrev"),
    }
    if "home_team_id" in out.columns:
        out = out.with_columns(
            pl.when(pl.col("team_id") == pl.col("home_team_id"))
            .then(pl.col(home))
            .otherwise(pl.col(away))
            .alias(name)
            for name, (home, away) in team_cols.items()
            if home in out.columns and away in out.columns
        )
    return out.select([c for c in _SHOTS_COLS if c in out.columns])


def _built_game_ids(base: Path, dataset: str, stem: str, season: int) -> list[int]:
    p = base / dataset / "parquet" / f"{stem}_{season}.parquet"
    if not p.exists():
        return []
    return (
        pl.read_parquet(p, columns=["game_id"])
        .get_column("game_id")
        .cast(pl.Int64)
        .unique()
        .to_list()
    )


def schedules_builder(season: int, *, raw_root: Path | str, base: Path) -> pl.DataFrame:
    """Released schedule = raw schedule + casts/dates + PBP/team_box/player_box flags."""
    # Every other builder reaches the raw tree through ingest, which resolves a
    # local checkout and the raw HTTP root alike. This one indexed the root
    # directly, so a scheduled run -- which passes the HTTP root as a str --
    # died on `unsupported operand type(s) for /: 'str' and 'str'`.
    from wbb_data_build import ingest

    raw = ingest.season_schedule(season, raw_root=raw_root)
    if raw is None:
        log.warning("schedules %s: no raw season schedule at the configured root", season)
        return pl.DataFrame()
    schedule = helper_wbb_schedule(
        raw,
        pbp_game_ids=_built_game_ids(base, "pbp", "play_by_play", season),
        team_box_game_ids=_built_game_ids(base, "team_box", "team_box", season),
        player_box_game_ids=_built_game_ids(base, "player_box", "player_box", season),
    )
    # helper_wbb_schedule stamps PBP / team_box / player_box -- wehoop's
    # PUBLISHED column names, which load_wbb_schedule() consumers read, so they
    # are left exactly as they are. The remaining game-level datasets get
    # in_<dataset> flags here; the master normalizes both families into one
    # in_* set so downstream sees a single convention.
    return schedule.with_columns(
        [
            pl.col("game_id")
            .cast(pl.Int64)
            .is_in(_built_game_ids(base, dataset, stem, season))
            .alias(f"in_{dataset}")
            for dataset, stem in (
                ("shots", "shots"),
                ("game_rosters", "game_rosters"),
                ("officials", "officials"),
            )
        ]
    )


def shots_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """Shots derive from the already-built play_by_play parquet (no extra I/O in R)."""
    p = base / "pbp" / "parquet" / f"play_by_play_{season}.parquet"
    if not p.exists():
        return pl.DataFrame()
    return shots_from_pbp(pl.read_parquet(p))


def _sidecar_builder(subdir: str, helper, *, fallback_subdir: str | None = None) -> object:
    """Per-game sidecar loop (R scripts 08/09): completed games, tryCatch skips.

    ``fallback_subdir`` recovers a game from a second raw location when the
    primary sidecar is absent. Used by game_rosters: its boxscore roster is
    byte-identical in the processed ``json/final`` summary (present for far
    more historical games than the recent-only ``game_rosters/json`` scrape),
    so pre-scrape seasons compile with zero HTTP. Purely additive -- for a
    game whose primary sidecar exists the fallback never fires, so
    current-season output is unchanged.
    """

    def _build(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
        from wbb_data_build import ingest

        def _one(gid: int) -> pl.DataFrame | None:
            payload = ingest.read_final(gid, raw_root=raw_root, subdir=subdir)
            if payload is None and fallback_subdir is not None:
                payload = ingest.read_final(gid, raw_root=raw_root, subdir=fallback_subdir)
            if payload is None:
                return None
            try:
                frame = helper(payload, season=season, game_id=gid)
            except Exception as e:  # R tryCatch(...) -> NULL parity
                log.warning("%s: parse failed for game %s: %s", subdir, gid, e)
                return None
            return frame if frame.height else None

        # Thread-pooled reads (I/O-bound HTTP in CI); input-order results keep
        # the concat byte-identical to the serial build.
        gids = ingest.season_completed_game_ids(season, raw_root=raw_root)
        frames = [f for f in ingest.parallel_map(_one, gids) if f is not None]
        if not frames:
            return pl.DataFrame()
        return pl.concat(frames, how="diagonal_relaxed")

    return _build


def _game_rosters_builder() -> object:
    from sportsdataverse.wbb import helper_wbb_game_rosters

    # Zero-HTTP backfill: fall back to json/final when the recent-only
    # game_rosters/json scrape is absent. Validated against 40 games spanning
    # the game_rosters/json scrape window (earliest, latest, and midpoint) --
    # zero divergence between the two sources' reshaped frames.
    return _sidecar_builder(
        "game_rosters/json", helper_wbb_game_rosters, fallback_subdir="json/final"
    )


def _officials_builder() -> object:
    from sportsdataverse.wbb import helper_wbb_officials

    return _sidecar_builder("officials/json", helper_wbb_officials)


def _per_entity_frames(
    subdir: str, season: int, raw_root: Path, helper, id_kw: str
) -> list[pl.DataFrame]:
    """R scripts 04/05/06: loop the season's per-entity JSONs, tryCatch skips."""
    from wbb_data_build import ingest

    def _one(eid: int) -> pl.DataFrame | None:
        payload = ingest.read_final(eid, raw_root=raw_root, subdir=f"{subdir}/json/{season}")
        if payload is None:
            return None
        try:
            frame = helper(payload, **{"season": season, id_kw: eid})
        except Exception as e:  # R tryCatch(...) -> NULL parity
            log.warning("%s: parse failed for entity %s: %s", subdir, eid, e)
            return None
        return frame if frame.height else None

    # Thread-pooled reads; input-order results keep _season_concat deterministic.
    eids = ingest.season_dir_ids(subdir, season, raw_root=raw_root)
    return [f for f in ingest.parallel_map(_one, eids) if f is not None]


def _season_concat(frames: list[pl.DataFrame]) -> pl.DataFrame:
    if not frames:
        return pl.DataFrame()
    # R: season-level distinct().
    return pl.concat(frames, how="diagonal_relaxed").unique(maintain_order=True, keep="first")


def rosters_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    from sportsdataverse.wbb import helper_wbb_rosters

    return _season_concat(
        _per_entity_frames("team_rosters", season, raw_root, helper_wbb_rosters, "team_id")
    )


def team_season_stats_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    from sportsdataverse.wbb import helper_wbb_team_season_stats

    return _season_concat(
        _per_entity_frames("team_stats", season, raw_root, helper_wbb_team_season_stats, "team_id")
    )


def _built_player_box(base: Path, season: int) -> pl.DataFrame | None:
    """The season's built player_box, or ``None`` when it has not been built."""
    pb = base / "player_box" / "parquet" / f"player_box_{season}.parquet"
    return pl.read_parquet(pb) if pb.exists() else None


def _player_box_identity(frame: pl.DataFrame | None) -> dict:
    """athlete_id -> identity from the season's built player_box (empty when absent)."""
    from sportsdataverse.nba import build_nba_player_identity_lookup

    if frame is None:
        return {}
    # The helper keeps each athlete's LAST row; player_box is written newest game
    # first, so sort oldest first to keep the latest team / jersey of the season.
    if "game_date" in frame.columns:
        frame = frame.sort("game_date", nulls_last=False, maintain_order=True)
    return build_nba_player_identity_lookup(frame)


def player_season_stats_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    from sportsdataverse.wbb import build_athlete_identity_lookup, helper_wbb_player_season_stats

    from wbb_data_build import ingest
    from wbb_data_build.season_lines import complete_from_box

    team_ids = ingest.season_dir_ids("team_rosters", season, raw_root=raw_root)
    payloads = ingest.parallel_map(
        lambda tid: ingest.read_final(tid, raw_root=raw_root, subdir=f"team_rosters/json/{season}"),
        team_ids,
    )
    rosters = dict(zip(team_ids, payloads))
    # Team rosters are current-only (ESPN ignores the season), so before them the
    # season's own player_box names the athlete, with their team and jersey that
    # season. A roster entry still wins where both exist.
    box = _built_player_box(base, season)
    lookup = _player_box_identity(box)
    lookup.update(build_athlete_identity_lookup({t: r for t, r in rosters.items() if r}))

    def _helper(payload: dict, *, season: int, athlete_id: int) -> pl.DataFrame:
        return helper_wbb_player_season_stats(
            payload, season=season, athlete_id=athlete_id, identity_lookup=lookup
        )

    lines = _season_concat(
        _per_entity_frames("player_season_stats", season, raw_root, _helper, "athlete_id")
    )
    # ESPN undercounts double-doubles in some seasons and has dropped some players: season_lines.py.
    return complete_from_box(lines, box)


def player_core_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """Athlete identity + bio for the athletes who appeared in ``season``.

    The raw tree is flat (``player_core/json/<athlete_id>.json``, one record per
    athlete -- the core-v2 athlete resource takes no season param), so "who
    played in season Y" comes from the season's already-built player_box.
    Requires player_box to have been built first under ``base``.

    What the season partition MEANS here: "the athletes who appeared in season
    Y, with their CURRENT bio". The season dimension is participation -- it is
    NOT the bio's vintage. ESPN overwrites height/weight/jersey in place, so
    era-correct bio is not obtainable from any ESPN endpoint, and
    ``current_team_id`` is the athlete's team TODAY, not their season team
    (that lives in player_box / player_season_stats). See
    ``sportsdataverse.nba.nba_player_core``.
    """
    from sportsdataverse.wbb import helper_wbb_player_core

    from wbb_data_build import ingest

    pb_path = base / "player_box" / "parquet" / f"player_box_{season}.parquet"
    if not pb_path.exists():
        log.warning(
            "player_core %s: no built player_box parquet at %s -- cannot resolve "
            "which athletes played this season (build player_box first)",
            season,
            pb_path,
        )
        return pl.DataFrame()
    # Only the ID SET is needed, not identity columns -- player_core *is* the
    # identity source. So this reads athlete_id straight off player_box rather
    # than going through an identity lookup (those exist to graft identity onto
    # the identity-less player_season_stats payload). It also keeps this builder
    # identical across all four leagues: wnba/wbb have no player_box-based
    # lookup, only a team_rosters-based one -- and team_rosters is exactly the
    # source ESPN cannot serve historically.
    athlete_ids = sorted(
        {
            int(a)
            for a in pl.read_parquet(pb_path, columns=["athlete_id"])["athlete_id"]
            .drop_nulls()
            .unique()
        }
    )

    def _one(aid: int) -> pl.DataFrame | None:
        payload = ingest.read_final(aid, raw_root=raw_root, subdir="player_core/json")
        if payload is None:
            return None
        try:
            frame = helper_wbb_player_core(payload, athlete_id=aid)
        except Exception as e:  # tryCatch(...) -> NULL parity with the sibling builders
            log.warning("player_core: parse failed for athlete %s: %s", aid, e)
            return None
        return frame if frame.height else None

    # Thread-pooled athlete reads (tens of thousands per season over HTTP in CI);
    # input-order results keep _season_concat deterministic.
    frames = [f for f in ingest.parallel_map(_one, athlete_ids) if f is not None]
    out = _season_concat(frames)
    if out.is_empty():
        return out
    # The helper is a pure athlete projection (it deliberately takes no season --
    # a core record is not season data). The season column belongs to the
    # PARTITION, so the builder stamps it, keeping the released frame
    # self-describing when seasons are concatenated.
    return out.select(pl.lit(season, dtype=pl.Int32).alias("season"), pl.all())


def standings_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    from sportsdataverse.wbb import helper_wbb_standings

    from wbb_data_build import ingest

    payload = ingest.read_final(season, raw_root=raw_root, subdir="standings/json")
    if payload is None:
        return pl.DataFrame()
    return helper_wbb_standings(payload, season=season)


def team_crosswalk_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """ESPN/Fox/Torvik team crosswalk -- ``sportsdataverse.wbb.wbb_team_crosswalk``.

    Reads LIVE ESPN + Fox + Torvik, not the raw repo, so ``raw_root``/``base``
    are accepted and ignored (the ``SEASON_BUILDERS`` signature). The sdv-py
    function raises ``CrosswalkSourceError`` when a source returns nothing, so
    a silently-empty crosswalk cannot reach the tree; the error propagates and
    the stage fails loudly.

    Torvik comes from the committed ``torvik/`` snapshot, not barttorvik.com,
    which 403s every datacenter IP (see ``torvik_snapshot``).
    """
    from sportsdataverse.wbb import wbb_team_crosswalk

    from wbb_data_build.torvik_snapshot import bart_teams

    return wbb_team_crosswalk(season=season, bart=bart_teams(season), yahoo=True)


def _espn_schedule_spine(season: int, base: Path) -> pl.DataFrame:
    """The season's committed ESPN schedule as an all-``espn_only`` schedule crosswalk.

    Torvik's women's data starts in 2021, so an earlier season has no Torvik game list to join
    onto: every ESPN game becomes a row with null Torvik columns, and ``alt_fill`` adds the Fox /
    Yahoo ids from the harvested history. Offline. A missing schedule raises.
    """
    from sportsdataverse.wbb.wbb_crosswalk import SCHEDULE_COLUMNS

    games = _tree_season(base, "schedules", season)
    out = games.select(
        pl.lit(season, dtype=pl.Int32).alias("season"),
        "game_date",
        pl.col("home_id").cast(pl.Int32).alias("home_espn_team_id"),
        pl.col("away_id").cast(pl.Int32).alias("away_espn_team_id"),
        pl.col("game_id").cast(pl.Int64).cast(pl.Utf8).alias("espn_game_id"),
        pl.lit("espn_only").alias("match_method"),
        pl.lit(None, dtype=pl.Float64).alias("match_confidence"),
    ).unique("espn_game_id", keep="first", maintain_order=True)
    null = [c for c in SCHEDULE_COLUMNS if c not in out.columns]
    return (
        out.with_columns(pl.lit(None, dtype=pl.Utf8).alias(c) for c in null)
        .select(SCHEDULE_COLUMNS)
        .sort("game_date", "espn_game_id")
    )


def schedule_crosswalk_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """ESPN/Torvik schedule crosswalk -- ``sportsdataverse.wbb.wbb_schedule_crosswalk``.

    Reads LIVE ESPN, not the raw repo, so ``raw_root`` is accepted and ignored
    (the ``SEASON_BUILDERS`` signature). Torvik's team list and game spine come
    from the committed ``torvik/`` snapshot when the season has one
    (``torvik_snapshot.schedule_inputs``): barttorvik.com 403s every datacenter
    IP, so without it the CI build fails the step every day. ``base`` locates the committed
    crosswalk whose Fox / Yahoo ids ``alt_fill.carry_forward`` keeps. Fox is skipped
    outright on this path (sdv-py passes ``fox=pl.DataFrame()``): only
    ``espn_team_id`` and ``bart_team`` are needed to resolve Torvik names, so
    the Fox title-casing behaviour cannot reach this dataset.

    Like the team crosswalk, sdv-py raises ``CrosswalkSourceError`` when a
    source returns nothing, so a silently-empty crosswalk cannot reach the tree.
    ``ncaa.add_ncaa_contest_id`` adds the stats.ncaa.org contest id last. A season before
    Torvik's first (2021) is built offline from the committed ESPN schedule instead
    (:func:`_espn_schedule_spine`).
    """
    from sportsdataverse._crosswalk_basketball_sources import TORVIK_FIRST_SEASON
    from sportsdataverse.wbb import wbb_schedule_crosswalk

    from wbb_data_build.alt_fill import carry_forward
    from wbb_data_build.ncaa import add_ncaa_contest_id
    from wbb_data_build.torvik_snapshot import fill_bart_winner, schedule_inputs

    if season < TORVIK_FIRST_SEASON["wbb"]:
        df = _espn_schedule_spine(season, Path(base))
    else:
        df = wbb_schedule_crosswalk(season=season, fox=True, yahoo=True, **schedule_inputs(season))
        df = fill_bart_winner(df, season, base)  # games finished since the Torvik snapshot
    df = carry_forward(df, "schedule_crosswalk", season, base)  # alt_fill's Fox / Yahoo ids
    path = Path(base) / "schedules" / "parquet" / f"wbb_schedule_{season}.parquet"
    if not path.exists():
        log.warning("No ESPN schedule for %s, score reconciliation unavailable", season)
        return add_ncaa_contest_id(df, season)
    return add_ncaa_contest_id(df, season, espn=pl.read_parquet(path))


def player_crosswalk_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """ESPN/Fox player crosswalk -- ``sportsdataverse.wbb.wbb_player_crosswalk``.

    Reads LIVE ESPN + Fox, not the raw repo, so ``raw_root`` is accepted and
    ignored (the ``SEASON_BUILDERS`` signature); ``base`` locates the committed
    crosswalk whose Fox / Yahoo ids ``alt_fill.carry_forward`` keeps. It calls
    ``wbb_team_crosswalk`` internally for the per-team ``fox_team_id``, so it
    inherits stage 13's ``CrosswalkSourceError`` guard: a source that returns
    nothing fails the stage instead of emitting an all-null crosswalk.

    A team whose ESPN display name no longer matches Fox resolves a null
    ``fox_team_id`` and its whole roster comes back ``unmatched``. That is the
    R behaviour too, not a Python shortfall -- see ``config.REGISTRY``.
    ``ncaa.add_ncaa_player_id`` adds the stats.ncaa.org player id last.
    """
    from sportsdataverse.wbb import wbb_player_crosswalk

    from wbb_data_build.alt_fill import carry_forward
    from wbb_data_build.ncaa import add_ncaa_player_id

    # alt_fill (droplet) filled Fox / Yahoo ids from the box-score history; keep them.
    df = carry_forward(wbb_player_crosswalk(season=season), "player_crosswalk", season, base)
    return add_ncaa_player_id(df, season)  # stats.ncaa.org ids from the wbb_groups aliases


def _tree_season(
    base: Path, dataset: str, season: int, columns: list[str] | None = None
) -> pl.DataFrame:
    """One built season out of the tree; a missing file raises, it is never a shorter history."""
    from wbb_data_build.config import REGISTRY

    spec = REGISTRY[dataset]
    path = Path(base) / dataset / "parquet" / f"{spec.stem}_{season}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{dataset} {season}: {path} is not built")
    return pl.read_parquet(path, columns=columns)


def rolling_windows_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """Each shooter's last-50 / last-200 attempt form through ``season``.

    sdv-py's ``college_shot_events`` + ``rolling_windows`` over the tree's ESPN shots, this season
    and every one back to the 2004 floor, dated by the tree's schedules. ESPN's athlete ids follow a
    player across seasons and schools, so ``career_baseline`` covers a transfer's whole career.

    Events are made one FULL season at a time and only then cut to this season's shooters:
    ``college_shot_events`` finds games ESPN logged twice by the share of repeated plays in the whole
    game, which a player filter would distort. Keeping only this season's shooters changes no row,
    since the windows are written, and ranked, for players with an attempt in ``season``.
    """
    from sportsdataverse.analytics.rolling_windows import (
        COLLEGE_SHOT_COLUMNS,
        college_shot_events,
        rolling_windows,
    )

    from wbb_data_build.config import FIRST_SEASON

    def _events(y: int) -> pl.DataFrame:
        shots = _tree_season(base, "shots", y, list(COLLEGE_SHOT_COLUMNS))
        return college_shot_events(shots, _tree_season(base, "schedules", y))

    current = _events(season)
    if current.is_empty():
        return pl.DataFrame()
    shooters = current["entity_id"].unique().implode()
    history = [
        _events(y).filter(pl.col("entity_id").is_in(shooters))
        for y in range(FIRST_SEASON["rolling_windows"], season)
    ]
    events = pl.concat([*history, current], how="vertical")
    return rolling_windows(events, season).with_columns(id_source=pl.lit("espn"))


def metric_curves_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """FG% by shot distance for the league, each Division I team and each player.

    Reads the ``ncaa_wbb_shots`` release (stats.ncaa.org shot charts, 2019 on, refreshed daily),
    not the tree. ``team_id`` is ESPN's; a player's ``entity_id`` is the NCAA id, which is new every
    season. A season with no file yet gives no rows; a failed download raises.
    """
    from sportsdataverse.analytics.metric_curves import (
        COLLEGE_SHOT_ATTEMPT_COLUMNS,
        college_shot_attempts,
        metric_curves,
    )
    from sportsdataverse.wbb import load_ncaa_wbb_shots

    shots = load_ncaa_wbb_shots(seasons=[season])
    if shots.is_empty():
        return pl.DataFrame()
    shots = shots.select(COLLEGE_SHOT_ATTEMPT_COLUMNS)
    return metric_curves(college_shot_attempts(shots, "wbb"), "wbb")


def percentiles_builder(season: int, *, raw_root: Path, base: Path) -> pl.DataFrame:
    """The season's 99-rung ladder of team-game rates, from the tree's team_box + schedules."""
    from sportsdataverse.analytics.basketball_percentiles import (
        basketball_percentiles,
        basketball_team_games,
    )

    games = basketball_team_games(
        _tree_season(base, "team_box", season), _tree_season(base, "schedules", season), "wbb"
    )
    return basketball_percentiles(games)


SEASON_BUILDERS: dict = {
    "schedules": schedules_builder,
    "shots": shots_builder,
    "game_rosters": _game_rosters_builder(),
    "officials": _officials_builder(),
    "rosters": rosters_builder,
    "team_season_stats": team_season_stats_builder,
    "player_season_stats": player_season_stats_builder,
    "player_core": player_core_builder,
    "standings": standings_builder,
    "team_crosswalk": team_crosswalk_builder,
    "schedule_crosswalk": schedule_crosswalk_builder,
    "player_crosswalk": player_crosswalk_builder,
    "rolling_windows": rolling_windows_builder,
    "metric_curves": metric_curves_builder,
    "percentiles": percentiles_builder,
}

#: Datasets whose builder never opens the raw repo (live-source crosswalks, and the
#: derived datasets, which read this tree or a release).
#: ``build_season`` skips the raw-root resolution for these.
NO_RAW_INPUT: frozenset = frozenset(
    {
        "team_crosswalk",
        "schedule_crosswalk",
        "player_crosswalk",
        "rolling_windows",
        "metric_curves",
        "percentiles",
    }
)


# --- season-level post-processing (after the per-game concat) -----------------
# sportsdataverse-py #1412: the second-chance play flags (pbp) and box columns
# (team_box, player_box). The count serves all four basketball leagues from
# sportsdataverse.nba.nba_second_chance with ``league=``.

#: The league the second-chance count reads the plays as.
SC_LEAGUE = "wbb"

#: The play columns ``sportsdataverse.nba.nba_second_chance`` documents as its input. Used only to read
#: each second-chance function's output schema from a zero-row frame, so a season with no plays still
#: ships the columns (typed, all null).
_SC_INPUT_SCHEMA: dict[str, pl.DataType] = {
    "game_id": pl.Int32,
    "game_play_number": pl.Int32,
    "period_number": pl.Int32,
    "start_quarter_seconds_remaining": pl.Float64,
    "team_id": pl.Int32,
    "type_text": pl.Utf8,
    "text": pl.Utf8,
    "shooting_play": pl.Boolean,
    "scoring_play": pl.Boolean,
    "home_score": pl.Int32,
    "away_score": pl.Int32,
    "home_team_id": pl.Int32,
    "away_team_id": pl.Int32,
    "athlete_id_1": pl.Int32,
    "athlete_id_2": pl.Int32,
}
_SC_BOX_KEYS = ("game_id", "team_id")
_SC_PLAYER_KEYS = ("game_id", "team_id", "athlete_id")


def _season_pbp(out: pl.DataFrame, base: str | Path) -> pl.DataFrame | None:
    """The already-built season pbp parquet under ``base`` for ``out``'s season, or None.

    The daily build runs pbp before team_box / player_box, so the plays the box
    columns count are the plays of the same run.
    """
    if "season" not in out.columns:
        return None
    seasons = out.get_column("season").drop_nulls().unique().to_list()
    if len(seasons) != 1:
        return None
    path = Path(base) / "pbp" / "parquet" / f"play_by_play_{int(seasons[0])}.parquet"
    if not path.is_file():
        # a standalone box build into a fresh base: say so, rather than ship silent nulls
        log.warning(
            "no built pbp at %s: the second-chance columns ship null (build pbp first)", path
        )
        return None
    return pl.read_parquet(path)


def _warn_uncovered(out: pl.DataFrame, pbp: pl.DataFrame | None, dataset: str) -> None:
    """Log the box games the built pbp does not carry (their second-chance columns are null).

    A game ESPN logged without plays is expected; a large count means the pbp parquet is stale
    for this build (the daily processor keeps building boxes after a failed pbp step).
    """
    if pbp is None or "game_id" not in pbp.columns or "game_id" not in out.columns:
        return
    have = pbp.get_column("game_id").unique().implode()
    missing = out.filter(pl.col("game_id").is_in(have) == False)["game_id"].n_unique()  # noqa: E712
    if missing:
        log.warning(
            "%s: %d game(s) not in the built pbp; their second-chance columns are null",
            dataset,
            missing,
        )


def _join_second_chance(out: pl.DataFrame, sc: pl.DataFrame, keys: tuple[str, ...]) -> pl.DataFrame:
    """``out`` with ``sc``'s columns left-joined on ``keys`` (null where a game has no plays)."""
    new = [c for c in sc.columns if c not in keys]
    out = out.drop(new, strict=False)  # a rebuilt frame is counted afresh
    for k in keys:
        if out.schema[k] != sc.schema[k]:
            raise TypeError(
                f"second-chance join key {k}: box {out.schema[k]} != count {sc.schema[k]}"
            )
    # m:1 -- one count row per key, so the box keeps its rows
    return out.join(sc, on=list(keys), how="left", validate="m:1", maintain_order="left")


#: a scratch column (a name no pbp carries) holding ESPN's game_play_number while the count runs
_SC_GPN = "__sc_game_play_number"
#: Where a leftover ``order_index`` waits while sdv-py counts in array order (see :func:`_hide_order_index`).
_SC_HIDDEN_ORDER = "__sc_hidden_order_index"


def _hide_order_index(pbp: pl.DataFrame) -> pl.DataFrame:
    """``pbp`` with ``order_index`` renamed out of sdv-py's sight, in place.

    sdv-py's second-chance functions follow a usable ``order_index`` on their own (sportsdataverse-py
    #1553), so a switch-off count must not hand them a leftover one: the published counts follow the
    switch. ``pbp_with_second_chance`` renames it back after the count.
    """
    return pbp.rename({"order_index": _SC_HIDDEN_ORDER}) if "order_index" in pbp.columns else pbp


def _counts_in_event_order(pbp: pl.DataFrame | None) -> bool:
    """True when the second-chance count should follow ``order_index``: the switch is on and the plays carry it.

    Both, not either: with ``SDV_PBP_EVENT_ORDER`` off a pbp that still carries ``order_index`` (a tree
    file left by an earlier switch-on run) is counted in today's array order, so the published counts
    always follow the switch.
    """
    return pbp is not None and "order_index" in pbp.columns and event_order_enabled()


def _plays_in_event_order(pbp: pl.DataFrame) -> pl.DataFrame:
    """``pbp`` with ``game_play_number`` replaced by its event order, for the second-chance count only.

    sdv-py's second-chance functions read each game in ``game_play_number`` order (ESPN's array
    position). A pbp built with ``SDV_PBP_EVENT_ORDER`` carries ``order_index`` (the repaired event
    order, sdv-py #1482: an and-one free throw after its basket, a putback rebound before it), so the
    count must follow that instead, or a putback is read after its own shot. The rule is sdv-py's
    ``_sort_in_play_order`` (#1493), per game: a game whose every row carries a distinct
    ``order_index`` is counted in that order, any other game (a partial or duplicated index) keeps
    ``game_play_number``. Unless :func:`_counts_in_event_order`, returned with any leftover ``order_index``
    hidden (:func:`_hide_order_index`), so the count stays in array order.
    """
    if not _counts_in_event_order(pbp):
        return _hide_order_index(pbp)
    raw_idx = pl.col("order_index")
    if pbp.schema["order_index"] in (pl.Categorical, pl.Enum):
        raw_idx = raw_idx.cast(pl.String)  # a Categorical/Enum cannot cast straight to a number
    idx = raw_idx.cast(pl.Int64, strict=False)
    usable = ((idx.null_count() == 0) & (idx.n_unique() == pl.len())).over("game_id")
    return pbp.with_columns(
        pl.when(usable)
        .then(idx)
        .otherwise(pl.col("game_play_number").cast(pl.Int64))
        .cast(pbp.schema["game_play_number"])
        .alias("game_play_number")
    )


def pbp_with_second_chance(out: pl.DataFrame) -> pl.DataFrame:
    """The season pbp plus sdv-py's second-chance play flags (sportsdataverse-py #1412).

    ``possession_number``, ``offense_team_id``, ``chance_number``, ``is_second_chance_possession``,
    ``is_second_chance_play`` and ``sc_play_pts``, appended after every existing column; rows and their
    order are unchanged. ``wbb_model_03_wp_enrich`` carries them into the published pbp.
    """
    if out.width <= 1:
        return out
    if _counts_in_event_order(out):
        # count in the event order, then put ESPN's game_play_number back (it is not rewritten)
        keep = out.with_columns(pl.col("game_play_number").alias(_SC_GPN))
        flagged = second_chance_plays(_plays_in_event_order(keep), league=SC_LEAGUE)
        flagged = flagged.with_columns(pl.col(_SC_GPN).alias("game_play_number")).drop(_SC_GPN)
    else:
        flagged = second_chance_plays(_hide_order_index(out), league=SC_LEAGUE)
        if _SC_HIDDEN_ORDER in flagged.columns:
            flagged = flagged.rename({_SC_HIDDEN_ORDER: "order_index"})
    # one dtype per id within the file: the offense id follows the frame's team_id (lossless)
    return flagged.with_columns(pl.col("offense_team_id").cast(out.schema["team_id"]))


def team_box_with_second_chance(out: pl.DataFrame, pbp: pl.DataFrame | None) -> pl.DataFrame:
    """The season team box plus sdv-py's second-chance team columns, counted from ``pbp``.

    ``sc_poss`` ... ``sc_ppp`` and the ``opp_sc_*`` columns of ``team_second_chance_box``
    (its ``opp_team_id`` is left out: the box carries the opponent already). Null on a game the plays
    do not cover; rows and their order are unchanged.
    """
    if out.width <= 1 or not set(_SC_BOX_KEYS) <= set(out.columns):
        return out
    src = _plays_in_event_order(pbp) if pbp is not None else pl.DataFrame(schema=_SC_INPUT_SCHEMA)
    sc = team_second_chance_box(src, league=SC_LEAGUE).drop("opp_team_id")
    return _join_second_chance(out, sc, _SC_BOX_KEYS)


def _names_players(pbp: pl.DataFrame) -> bool:
    """The plays name a shooter and a passer somewhere: both id columns exist and carry a value.

    A column the writer padded as a typed null (``models.add_declared_columns``) counts as absent,
    so a rebuilt 2004 / 2005 pbp still ships null player columns rather than zeros.
    """
    return all(
        c in pbp.columns and pbp.get_column(c).null_count() < pbp.height
        for c in ("athlete_id_1", "athlete_id_2")
    )


def player_box_with_second_chance(out: pl.DataFrame, pbp: pl.DataFrame | None) -> pl.DataFrame:
    """The season player box plus sdv-py's second-chance player columns, counted from ``pbp``.

    ``sc_fga`` ... ``sc_fg_pct`` of ``player_second_chance_box`` (the shooter gets the field goals and
    free throws, the passer the assist). Zero for a boxed player with none in a counted game; null on a
    game the plays do not cover and on a box row without an athlete id. Rows and their order are unchanged.
    """
    if out.width <= 1 or not set(_SC_PLAYER_KEYS) <= set(out.columns):
        return out
    if pbp is not None and not _names_players(pbp):
        # a season whose plays name no shooter / passer (2004, 2005): no player counts (null, not zero)
        log.warning(
            "the built pbp has no athlete_id_1 / athlete_id_2: player second-chance columns ship null"
        )
        pbp = None
    src = _plays_in_event_order(pbp) if pbp is not None else pl.DataFrame(schema=_SC_INPUT_SCHEMA)
    sc = player_second_chance_box(src, out, league=SC_LEAGUE)
    return _join_second_chance(out, sc, _SC_PLAYER_KEYS)


def second_chance_columns() -> dict[str, tuple[str, ...]]:
    """The columns each release gains, read from the sdv-py functions' own (empty) output.

    ``{"pbp": ..., "team_box": ..., "player_box": ...}``, in the order they are appended.
    """
    empty = pl.DataFrame(schema=_SC_INPUT_SCHEMA)
    plays = [
        c for c in second_chance_plays(empty, league=SC_LEAGUE).columns if c not in _SC_INPUT_SCHEMA
    ]
    team = team_second_chance_box(empty, league=SC_LEAGUE).drop("opp_team_id").columns
    player = player_second_chance_box(empty, league=SC_LEAGUE).columns
    return {
        "pbp": tuple(plays),
        "team_box": tuple(c for c in team if c not in _SC_BOX_KEYS),
        "player_box": tuple(c for c in player if c not in _SC_PLAYER_KEYS),
    }


def pbp_season_postprocess(out: pl.DataFrame, *, base: str | Path = "wbb") -> pl.DataFrame:
    """The second-chance play flags, counted on the season's plays."""
    return pbp_with_second_chance(out)


def team_box_season_postprocess(out: pl.DataFrame, *, base: str | Path = "wbb") -> pl.DataFrame:
    """The second-chance team columns, counted from the season's built pbp."""
    pbp = _season_pbp(out, base)
    _warn_uncovered(out, pbp, "team_box")
    return team_box_with_second_chance(out, pbp)


def player_box_season_postprocess(out: pl.DataFrame, *, base: str | Path = "wbb") -> pl.DataFrame:
    """The second-chance player columns, counted from the season's built pbp."""
    pbp = _season_pbp(out, base)
    _warn_uncovered(out, pbp, "player_box")
    return player_box_with_second_chance(out, pbp)


#: reshaper key -> season-level step run on the concatenated season frame, before it is written.
SEASON_POSTPROCESS: dict = {
    "pbp": pbp_season_postprocess,
    "team_box": team_box_season_postprocess,
    "player_box": player_box_season_postprocess,
}
