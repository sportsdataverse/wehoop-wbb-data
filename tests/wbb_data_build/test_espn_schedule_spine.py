"""A season before Torvik's first (2021) builds its schedule crosswalk from the ESPN schedule, offline."""

from __future__ import annotations

from datetime import date

import polars as pl
import pytest
from wbb_data_build import ncaa, reshapers


def _schedule(base, season: int, ids: list[int]) -> None:
    out = base / "schedules" / "parquet"
    out.mkdir(parents=True)
    n = len(ids)
    pl.DataFrame(
        {
            "game_id": ids,
            "game_date": [date(season - 1, 11, 14 + i) for i in range(n)],
            "home_id": [2579] * n,
            "away_id": [41] * n,
        }
    ).write_parquet(out / f"wbb_schedule_{season}.parquet")


@pytest.fixture()
def offline(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the pre-Torvik path must not call the live builder")

    monkeypatch.setattr("sportsdataverse.wbb.wbb_schedule_crosswalk", boom)
    # The NCAA leg reads releases; it has its own tests (test_ncaa.py).
    monkeypatch.setattr(
        ncaa,
        "add_ncaa_contest_id",
        lambda df, season, espn=None: ncaa._null(df, "ncaa_contest_id", ncaa.GAME_ANCHOR),
    )


def test_2020_is_every_espn_game_with_the_published_schema(tmp_path, offline):
    _schedule(tmp_path, 2020, [401166102, 401166101])
    out = reshapers.schedule_crosswalk_builder(2020, raw_root=tmp_path, base=tmp_path)

    assert dict(out.schema) == {
        "season": pl.Int32,
        "game_date": pl.Date,
        "home_espn_team_id": pl.Int32,
        "away_espn_team_id": pl.Int32,
        "espn_game_id": pl.Utf8,
        "bart_muid": pl.Utf8,
        "bart_team1": pl.Utf8,
        "bart_team2": pl.Utf8,
        "bart_winner": pl.Utf8,
        "fox_game_id": pl.Utf8,
        "yahoo_game_id": pl.Utf8,
        "ncaa_contest_id": pl.Utf8,
        "match_method": pl.Utf8,
        "match_confidence": pl.Float64,
    }
    assert out["espn_game_id"].to_list() == ["401166102", "401166101"]  # by date
    assert out.row(0)[:5] == (2020, date(2019, 11, 14), 2579, 41, "401166102")
    assert out["match_method"].unique().to_list() == ["espn_only"]
    assert out["bart_muid"].null_count() == 2


def test_a_missing_espn_schedule_raises(tmp_path, offline):
    with pytest.raises(FileNotFoundError, match="schedules 2019"):
        reshapers.schedule_crosswalk_builder(2019, raw_root=tmp_path, base=tmp_path)


def test_torviks_first_season_still_uses_the_live_builder(tmp_path, offline):
    with pytest.raises(AssertionError, match="must not call the live builder"):
        reshapers.schedule_crosswalk_builder(2021, raw_root=tmp_path, base=tmp_path)
