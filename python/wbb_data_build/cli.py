"""CLI -- mirrors the R processor's per-dataset invocation."""

from __future__ import annotations

import argparse
import os

from wbb_data_build import ingest, publish
from wbb_data_build._logging import get_logger
from wbb_data_build.build import SeasonBuildError, build_season
from wbb_data_build.config import REGISTRY

log = get_logger()


def _empty_is_expected(dataset: str, season: int, raw_root: str | None) -> bool:
    """True only when an empty build is an off-season date: the schedule LOADED, lists 0 ``game_json``
    games, and passes :data:`ingest.EMPTY_GRACE_HOURS`' plausibility rule (no completed game, or none
    started more than that long ago; an unknown start counts as started).

    Checked for every dataset, per-game ones included (one parquet read), so a per-game build that
    comes back empty while the schedule lists games is a failure here even if ``build_season``
    ever stops raising. An unreadable schedule, or one that lists games, with nothing built is a
    failure, never "nothing built".
    """
    try:
        ids, ok = ingest.schedule_listing(season, raw_root=ingest.raw_root(raw_root))
    except Exception:  # noqa: BLE001 - unreadable is not empty
        return False
    return ids == [] and ok


# Exit code for a failed release check after a successful build + publish. The
# daily processor keys on it: the season still fails, but its tree files are
# fresh, so wp_enrich may read them.
GAP_RC = 3
# Exit code for a season build that failed loudly (a failed game, or nothing built):
# nothing was written or published for that season.
BUILD_FAILED_RC = 1
# Exit code for a range that built nothing (every season's schedule listed no game yet, or a
# season-level build came out empty under --allow-empty): nothing was written, so the tree
# still holds the previous run's file. The daily processor keys on it to skip whatever reads
# that file (wp_enrich, shots) instead of republishing it as fresh. Not a failure.
NOTHING_BUILT_RC = 4


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="wbb_data_build",
        description=(
            "Build (and optionally publish) one dataset for a season range. Every season in the range "
            "runs: a failed season does not stop the others, which are written and, with --publish, "
            "published. The exit code is non-zero if any season failed, and the release "
            "season-contiguity check still runs after --publish."
        ),
    )
    p.add_argument("--dataset", required=True, choices=sorted(REGISTRY))
    p.add_argument("-s", "--start", type=int, required=True)
    p.add_argument("-e", "--end", type=int, required=True)
    p.add_argument("--base", default="wbb")
    p.add_argument("--raw-root", default=None)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--publish", action="store_true")
    g.add_argument("--dry-run", action="store_true")
    p.add_argument(
        "--allow-gaps",
        action="store_true",
        help="skip the release season-contiguity check after --publish (a backfill filling a hole season by season)",
    )
    p.add_argument(
        "--allow-blank-second-chance",
        action="store_true",
        help="team_box / player_box: build without the season's built pbp under --base, second-chance columns "
        "blank, instead of failing. For a comparison: not with --publish",
    )
    p.add_argument(
        "--allow-empty",
        action="store_true",
        help=(
            "a season whose schedule lists no games (an off-season date) is not an error; "
            "a failed game or a season whose listed games reshape to nothing always is"
        ),
    )
    p.add_argument(
        "--skip-games",
        default=os.environ.get("SDV_WBB_SKIP_GAMES", ""),
        help="Comma-separated game ids allowed to fail (a permanently bad payload); off by default, "
        "each is logged. Also read from SDV_WBB_SKIP_GAMES.",
    )
    a = p.parse_args(argv)
    if a.allow_blank_second_chance and a.publish:
        p.error("--allow-blank-second-chance builds boxes to compare, not to --publish")
    try:
        parts = [x for x in a.skip_games.replace(" ", "").split(",") if x]
        if not all(x.isascii() and x.isdigit() and int(x) > 0 for x in parts):
            raise ValueError(a.skip_games)
        skip = frozenset(int(x) for x in parts)
    except ValueError:
        p.error(
            f"--skip-games / SDV_WBB_SKIP_GAMES must be comma-separated integer game ids, got {a.skip_games!r}"
        )
    failed: list[int] = []
    built_any = False
    for season in range(a.start, a.end + 1):
        try:
            df = build_season(
                a.dataset,
                season,
                base=a.base,
                raw_root=a.raw_root,
                publish_release=a.publish,
                dry_run=a.dry_run,
                allow_empty=a.allow_empty,
                allow_blank_second_chance=a.allow_blank_second_chance,
                skip_games=skip,
            )
        except SeasonBuildError as exc:
            log.error("%s", exc)
            failed.append(season)
            continue
        except Exception:  # noqa: BLE001 - a write/publish error fails this season, not the range
            log.exception("%s %s: build failed", a.dataset, season)
            failed.append(season)
            continue
        if df.height == 0 and not (
            a.allow_empty and _empty_is_expected(a.dataset, season, a.raw_root)
        ):
            # A season-level builder (schedules, shots, ...) with 0 rows, or a per-game build
            # whose schedule cannot be read: not an off-season date, so a failure (exit 1).
            log.error(
                "%s %s: built 0 rows (no --allow-empty, or the schedule is unreadable, lists "
                "games, or shows an outage); failing the season",
                a.dataset,
                season,
            )
            failed.append(season)
            continue
        built_any = built_any or df.height > 0
        log.info("%s %s: season complete -- %d rows", a.dataset, season, df.height)
    gap = False
    if a.publish and not a.allow_gaps:
        # Checked even when a season failed: the seasons around it are already published, and
        # a hole they leave in the release must be reported, not hidden behind the build error.
        try:
            publish.check_release_contiguous(REGISTRY[a.dataset])
        except publish.SeasonGapError as exc:
            log.error("%s", exc)
            gap = True
    if failed:
        log.error("%s: season(s) %s FAILED; see the errors above", a.dataset, failed)
        return BUILD_FAILED_RC
    if gap and not built_any:
        # A hole in the release and nothing fresh in the tree: a plain failure.
        return BUILD_FAILED_RC
    if gap:
        return GAP_RC
    if not built_any:
        log.warning(
            "NOTHING_BUILT_RC=4 %s: the schedule loaded and lists no game_json game for season(s) %s-%s; "
            "the tree keeps its previous files",
            a.dataset,
            a.start,
            a.end,
        )
        return NOTHING_BUILT_RC
    return 0
