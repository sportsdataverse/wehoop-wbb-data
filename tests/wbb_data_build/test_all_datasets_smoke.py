"""Every implemented dataset builds end-to-end from the fixture raw tree.

Per-game datasets use the 3-game fixture seasons; season-level datasets use
whichever fixture season carries their raw inputs (2025 for the four with
2025 releases, 2026 for the tags that only publish 2026). All three crosswalks
are Python-built but read live ESPN/Fox/Torvik rather than the raw repo, so they
are skipped here rather than faked against a fixture.
"""

from pathlib import Path

import pytest
from wbb_data_build import publish
from wbb_data_build.build import build_season
from wbb_data_build.config import REGISTRY

FX = Path(__file__).parent.parent / "fixtures"

_SEASON = {
    "pbp": 2025,
    "schedules": 2025,
    "team_box": 2025,
    "player_box": 2025,
    "shots": 2026,
    "game_rosters": 2026,
    "officials": 2026,
    "rosters": 2026,
    "player_season_stats": 2026,
    # 2025, not 2026 like this league's player_season_stats: player_core is
    # keyed off the built player_box (which athletes played that season), and
    # the player_box fixture season is 2025.
    "player_core": 2025,
    "team_season_stats": 2026,
    "standings": 2026,
}


# These ARE Python-built, but from LIVE ESPN/Fox/Torvik -- there is no raw
# fixture to build them from, so this offline smoke test skips them.
_LIVE_ONLY = {"team_crosswalk", "schedule_crosswalk", "player_crosswalk"}
# Built from this repo's tree and a release, not the raw tree: test_derived_datasets.py.
_DERIVED = {"rolling_windows", "metric_curves", "percentiles"}


@pytest.mark.parametrize("dataset", sorted(REGISTRY))
def test_each_dataset_builds(dataset, tmp_path):
    if dataset in _LIVE_ONLY:
        pytest.skip(f"{dataset} builds from live sources; no raw fixture")
    if dataset in _DERIVED:
        pytest.skip(f"{dataset} has its own test, on real tree files")
    season = _SEASON[dataset]
    if dataset == "shots":  # shots read the built pbp parquet
        build_season("pbp", season, base=tmp_path, raw_root=FX / "raw")
    if dataset == "player_core":  # player_core reads the built player_box parquet
        build_season(
            "player_box", season, base=tmp_path, raw_root=FX / "raw", allow_blank_second_chance=True
        )
    if dataset == "pbp":
        # pbp reaches the release only through wp_enrich: a publish of the plain
        # build is refused by design, dry runs included (see test_wp_enrich.py),
        # so this builds the tree and asserts that refusal instead.
        df = build_season(
            dataset, season, base=tmp_path, raw_root=FX / "raw", allow_blank_second_chance=True
        )
        with pytest.raises(publish.UnenrichedPbpError):
            publish.publish_dataset(REGISTRY["pbp"], season, base=tmp_path, dry_run=True)
    else:
        df = build_season(
            dataset,
            season,
            base=tmp_path,
            raw_root=FX / "raw",
            dry_run=True,
            allow_blank_second_chance=True,
        )
    assert df.height > 0
    spec = REGISTRY[dataset]
    assert (tmp_path / spec.dataset / "parquet" / f"{spec.stem}_{season}.parquet").exists()
    csv = tmp_path / spec.dataset / "csv" / f"{spec.stem}_{season}.csv"
    assert csv.exists() == spec.write_tree_csv
