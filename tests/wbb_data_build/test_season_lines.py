"""season_lines: ESPN's player season lines, completed from the season's own box scores.

Every frame is a real extract of published files (fixtures/season_lines/README.md).
"""

from pathlib import Path

import polars as pl
import pytest
from wbb_data_build import complete_season_lines, publish
from wbb_data_build.season_lines import SOURCE_COL, complete_from_box

FX = Path(__file__).parent / "fixtures" / "season_lines"
KEY = ["athlete_id", "category", "stat_name"]


def _read(kind: str, season: int) -> pl.DataFrame:
    return pl.read_parquet(FX / f"{kind}_{season}.parquet")


def _completed(season: int) -> pl.DataFrame:
    return complete_from_box(_read("lines", season), _read("box", season))


def _values(df: pl.DataFrame, athlete: int) -> dict[tuple[str, str], str]:
    rows = df.filter(pl.col("athlete_id") == athlete)
    return {
        (c, n): v for c, n, v in rows.select("category", "stat_name", "display_value").iter_rows()
    }


def test_box_scores_reproduce_espns_own_lines():
    """Drop every ESPN stat but games played for 41 players of 2024 and rebuild them from the box."""
    espn = _read("lines", 2024)
    template = espn.filter(pl.col("athlete_id") == espn["athlete_id"][0])
    stripped = pl.concat([template, espn.filter(pl.col("stat_name") == "gamesPlayed")]).unique(
        KEY, keep="first", maintain_order=True
    )
    rebuilt = complete_from_box(stripped, _read("box", 2024)).filter(
        pl.col(SOURCE_COL) == "player_box"
    )
    both = rebuilt.join(espn, on=KEY, how="inner", suffix="_espn")

    assert rebuilt["athlete_id"].n_unique() == 40
    assert both.height == rebuilt.height, "a rebuilt stat has a name ESPN does not use"
    differ = both.filter(
        pl.col("display_value").ne_missing(pl.col("display_value_espn"))
        | pl.col("value").ne_missing(pl.col("value_espn"))
    )
    assert differ.is_empty(), "all 1,520 rebuilt values are ESPN's own"


def test_undercounted_double_doubles_are_raised_and_marked():
    """2019-20: ESPN gives these five no double-double; the box scores hold 20 to 23 each."""
    before, after = _read("lines", 2020), _completed(2020)
    key = ("miscellaneous", "doubleDouble")
    boxed = {3907756: "23", 4066533: "20", 4068333: "21", 4280841: "22", 4597030: "23"}
    for athlete, count in boxed.items():
        assert _values(before, athlete)[key] == "0"
        assert _values(after, athlete)[key] == count
    raised = after.filter(pl.col("stat_name") == "doubleDouble")
    assert set(raised[SOURCE_COL]) == {"player_box"}


@pytest.mark.parametrize("season", [2018, 2020, 2024])
def test_espns_other_values_never_change(season):
    before, after = _read("lines", season), _completed(season)
    head = after.head(before.height)
    assert head.select(KEY).equals(before.select(KEY)), "existing rows moved"
    changed = head.filter(pl.col(SOURCE_COL) == "player_box")
    assert set(changed["stat_name"]) <= {"doubleDouble", "tripleDouble"}
    kept = head[SOURCE_COL] == "espn"
    assert head.filter(kept).drop(SOURCE_COL).equals(before.filter(kept))
    old = before.filter(~kept)["value"].fill_null(0)
    assert (changed["value"] > old).all(), "a count may only go up"
    assert after.select(KEY).is_duplicated().sum() == 0


@pytest.mark.parametrize("athlete", [3146291, 4068442, 4068184])
def test_a_player_espn_has_no_line_for_gets_one(athlete):
    assert _read("lines", 2018).filter(pl.col("athlete_id") == athlete).is_empty()
    line = _completed(2018).filter(pl.col("athlete_id") == athlete)
    box = _read("box", 2018).filter((pl.col("athlete_id") == athlete) & ~pl.col("did_not_play"))
    got = _values(line, athlete)
    assert got["averages", "gamesPlayed"] == str(box["game_id"].n_unique())
    assert got["totals", "points"] == str(box["points"].sum())
    assert set(line[SOURCE_COL]) == {"player_box"}
    latest = box.sort("game_date").row(-1, named=True)
    for col in ("athlete_display_name", "team_id", "team_display_name"):
        assert line[col].unique().to_list() == [latest[col]]


def test_missing_totals_are_added():
    before, after = _read("lines", 2018), _completed(2018)
    for athlete in (3056736, 3906826, 4065876):  # averages only, and the box holds every game
        assert ("totals", "points") not in _values(before, athlete)
        assert ("totals", "points") in _values(after, athlete)


def test_nothing_is_added_when_the_box_is_short_of_games():
    lines, box = _read("lines", 2018), _read("box", 2018)
    # ESPN counts one game for this player: take away the row of the game they played.
    short = box.filter((pl.col("athlete_id") != 3056736) | pl.col("did_not_play"))
    assert short.height == box.height - 1
    after = complete_from_box(lines, short)
    assert set(_values(after, 3056736)) == set(_values(lines, 3056736))
    assert ("totals", "points") in _values(after, 3906826), "the others still get theirs"


def test_a_game_that_lists_a_player_under_both_teams_counts_once():
    box = _read("box", 2024).filter(pl.col("athlete_id") == 4705632)
    assert box.filter(pl.col("game_id") == 401583922)["team_id"].n_unique() == 2
    line = complete_from_box(_read("lines", 2024).filter(pl.col("athlete_id") != 4705632), box)
    got = _values(line, 4705632)
    assert got["averages", "gamesPlayed"] == str(box["game_id"].n_unique()) == "2"
    assert (
        got["averages", "gamesPlayed"]
        == _values(_read("lines", 2024), 4705632)["averages", "gamesPlayed"]
    )


@pytest.mark.parametrize("box", [None, "empty"])
def test_without_a_box_only_the_source_column_is_added(box):
    lines = _read("lines", 2024)
    frame = _read("box", 2024).clear() if box else None
    out = complete_from_box(lines, frame)
    assert out.drop(SOURCE_COL).equals(lines)
    assert set(out[SOURCE_COL]) == {"espn"}


def test_the_made_attempted_halves_follow_their_parent():
    added = _completed(2018).filter(pl.col("athlete_id") == 3146291)
    pairs = added.filter(pl.col("stat_name").str.count_matches("-", literal=True) == 1)
    assert pairs.height > 0
    names = set(_read("lines", 2018)["stat_name"])
    split = {p for n in pairs["stat_name"] for p in n.split("-")}
    got = _values(added, 3146291)
    if split & names:
        for cat, name, shown in pairs.select("category", "stat_name", "display_value").iter_rows():
            assert [got[cat, p] for p in name.split("-")] == shown.split("-")
    else:  # published before the halves existed
        assert not split & set(added["stat_name"])


def test_a_published_season_is_completed_once(tmp_path, monkeypatch):
    """The by-hand tool starts from the committed file, publishes through the guard, and never runs twice."""
    for kind, folder in (("lines", "player_season_stats"), ("box", "player_box")):
        out = tmp_path / folder / "parquet"
        out.mkdir(parents=True)
        _read(kind, 2020).write_parquet(out / f"{folder}_2020.parquet")
    runs = []
    monkeypatch.setattr(
        publish,
        "publish_dataset",
        lambda spec, season, **kw: runs.append((spec.dataset, season, kw)),
    )

    assert complete_season_lines.main(["2020", "--base", str(tmp_path)]) == 0
    done = pl.read_parquet(
        tmp_path / "player_season_stats/parquet/player_season_stats_2020.parquet"
    )
    want = _completed(2020)
    assert done.select(want.columns).equals(want)
    assert runs == [("player_season_stats", 2020, {"base": str(tmp_path), "dry_run": True})]

    assert complete_season_lines.main(["2020", "--base", str(tmp_path), "--publish"]) == 0
    assert len(runs) == 1, "a completed season was published again"
