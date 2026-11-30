"""The second-chance columns the pbp / team_box / player_box releases carry (sportsdataverse-py #1412).

Fixture: one real released game, 401724564 (2024-25, team 153 vs team 2390), sliced from the released
``wbb/{pbp,team_box,player_box}/parquet/*_2025.parquet`` (see ``tests/fixtures/README.md``). Its expected
values are the hand counts in sportsdataverse-py ``tests/fixtures/second_chance/hand_counts.yaml``
(counted play by play from the text, independently of the code), so these tests check the producer
wiring against a count, not against the function's own output.
"""

from pathlib import Path

import polars as pl
import pytest
from wbb_data_build.models import polars_schema
from wbb_data_build.reshapers import (
    _SC_INPUT_SCHEMA,
    SEASON_POSTPROCESS,
    pbp_with_second_chance,
    player_box_season_postprocess,
    player_box_with_second_chance,
    second_chance_columns,
    team_box_season_postprocess,
    team_box_with_second_chance,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "released"
GAME = 401724564

PLAY_COLUMNS = {
    "possession_number": pl.Int64,
    "offense_team_id": pl.Int32,
    "chance_number": pl.Int64,
    "is_second_chance_possession": pl.Boolean,
    "is_second_chance_play": pl.Boolean,
    "sc_play_pts": pl.Int64,
}

#: sportsdataverse-py tests/fixtures/second_chance/hand_counts.yaml, wbb_401724564 teams
HAND_TEAMS = {
    2390: {"sc_fga": 9, "sc_fgm": 4, "sc_fg3a": 3, "sc_fg3m": 2, "sc_fta": 0, "sc_ftm": 0, "sc_fg_pts": 10,
           "sc_ft_pts": 0, "sc_ast": 2, "sc_pts": 10, "sc_poss": 11},
    153: {"sc_fga": 10, "sc_fgm": 5, "sc_fg3a": 5, "sc_fg3m": 1, "sc_fta": 6, "sc_ftm": 4, "sc_fg_pts": 11,
          "sc_ft_pts": 4, "sc_ast": 3, "sc_pts": 15, "sc_poss": 13},
}  # fmt: skip
#: the same file's players (team_athlete); a stat it leaves out is 0
HAND_PLAYERS = {
    (153, 4433489): {"sc_fga": 3, "sc_fgm": 2, "sc_fg3a": 1, "sc_fta": 2, "sc_ftm": 1, "sc_fg_pts": 4,
                     "sc_ft_pts": 1, "sc_ast": 2},
    (153, 4898548): {"sc_fga": 3, "sc_fgm": 2, "sc_fta": 4, "sc_ftm": 3, "sc_fg_pts": 4, "sc_ft_pts": 3},
    (153, 5174423): {"sc_ast": 1},
    (2390, 4433658): {"sc_fga": 1, "sc_fgm": 1, "sc_fg_pts": 2, "sc_ast": 1},
}  # fmt: skip
COUNTS = (
    "sc_fga",
    "sc_fgm",
    "sc_fg3a",
    "sc_fg3m",
    "sc_fta",
    "sc_ftm",
    "sc_fg_pts",
    "sc_ft_pts",
    "sc_ast",
)


def _fixture(ds: str) -> pl.DataFrame:
    return pl.read_parquet(FIXTURES / f"second_chance_{GAME}_{ds}.parquet")


@pytest.fixture
def base(tmp_path) -> Path:
    """A build tree holding the game's pbp the way the pbp build writes it (flags included)."""
    pbp = pbp_with_second_chance(_fixture("pbp"))
    (tmp_path / "pbp" / "parquet").mkdir(parents=True)
    pbp.write_parquet(tmp_path / "pbp" / "parquet" / "play_by_play_2025.parquet")
    return tmp_path


def test_pbp_gains_the_play_flags_after_every_column_and_keeps_its_rows():
    pbp = _fixture("pbp")
    out = SEASON_POSTPROCESS["pbp"](pbp, base="nonexistent-base")
    assert out.columns == [*pbp.columns, *PLAY_COLUMNS]
    assert {c: out.schema[c] for c in PLAY_COLUMNS} == PLAY_COLUMNS
    assert out.select(pbp.columns).equals(pbp)
    counted = (
        out.filter(pl.col("is_second_chance_play") == True)
        .group_by("offense_team_id")
        .agg(pl.col("sc_play_pts").sum())
    )
    assert dict(counted.iter_rows()) == {t: v["sc_pts"] for t, v in HAND_TEAMS.items()}


def test_team_box_matches_the_hand_count(base):
    box = _fixture("team_box")
    out = team_box_season_postprocess(box, base=base)
    assert out.height == box.height
    assert out.select(box.columns).equals(box)
    assert "opp_team_id" not in out.columns
    for team, want in HAND_TEAMS.items():
        row = out.filter(pl.col("team_id") == team).row(0, named=True)
        assert {k: row[k] for k in want} == want, team
        other = HAND_TEAMS[next(t for t in HAND_TEAMS if t != team)]
        assert row["opp_sc_pts"] == other["sc_pts"]
        assert row["sc_pts_unattributed"] == 0


def test_player_box_matches_the_hand_count(base):
    box = _fixture("player_box")
    out = player_box_season_postprocess(box, base=base)
    assert out.height == box.height
    assert out.select(box.columns).equals(box)
    for (team, athlete), want in HAND_PLAYERS.items():
        row = out.filter((pl.col("team_id") == team) & (pl.col("athlete_id") == athlete)).row(
            0, named=True
        )
        assert {k: row[k] for k in COUNTS} == {k: want.get(k, 0) for k in COUNTS}, (team, athlete)
    sums = out.group_by("team_id").agg(pl.col("sc_pts").sum())
    assert dict(sums.iter_rows()) == {t: v["sc_pts"] for t, v in HAND_TEAMS.items()}


def test_a_season_without_built_plays_ships_the_columns_null():
    box = _fixture("team_box")
    out = team_box_season_postprocess(box, base="nonexistent-base")
    assert out.height == box.height
    assert out["sc_pts"].null_count() == box.height
    players = player_box_with_second_chance(_fixture("player_box"), None)
    assert players["sc_pts"].null_count() == players.height


def test_the_empty_input_schema_is_one_the_count_accepts():
    empty = pl.DataFrame(schema=_SC_INPUT_SCHEMA)
    assert team_box_with_second_chance(_fixture("team_box"), empty)["sc_pts"].null_count() == 2


def test_a_join_key_dtype_mismatch_raises_instead_of_casting(base):
    box = _fixture("team_box").with_columns(pl.col("team_id").cast(pl.Int64))
    with pytest.raises(TypeError, match="team_id"):
        team_box_season_postprocess(box, base=base)


def test_a_rebuilt_box_is_counted_afresh(base):
    once = team_box_season_postprocess(_fixture("team_box"), base=base)
    twice = team_box_season_postprocess(once, base=base)
    assert twice.columns == once.columns and twice.equals(once)


@pytest.mark.parametrize("dataset", ["pbp", "team_box", "player_box"])
def test_the_models_declare_the_columns_with_the_dtypes_the_count_writes(dataset, base):
    declared = polars_schema(dataset)
    if dataset == "pbp":
        written = pbp_with_second_chance(_fixture("pbp"))
    else:
        written = SEASON_POSTPROCESS[dataset](_fixture(dataset), base=base)
    cols = second_chance_columns()[dataset]
    assert {c: declared.get(c) for c in cols} == {c: written.schema[c] for c in cols}


def test_a_game_the_plays_do_not_cover_is_null_and_a_covered_one_is_not(base):
    box = _fixture("team_box")
    other = box.with_columns(pl.lit(1, dtype=pl.Int32).alias("game_id"))  # a game with no plays
    out = team_box_season_postprocess(pl.concat([box, other]), base=base)
    assert out.height == 2 * box.height
    assert out.filter(pl.col("game_id") == GAME)["sc_pts"].null_count() == 0
    assert out.filter(pl.col("game_id") == 1)["sc_pts"].null_count() == box.height


def test_a_rebuilt_player_box_is_counted_afresh(base):
    once = player_box_season_postprocess(_fixture("player_box"), base=base)
    twice = player_box_season_postprocess(once, base=base)
    assert twice.columns == once.columns and twice.equals(once)


def test_plays_without_a_passer_column_ship_null_player_columns():
    """2004 and 2005 pbp carry no athlete_id_2: the player columns are null, not zero."""
    pbp = _fixture("pbp").drop("athlete_id_2")
    out = player_box_with_second_chance(_fixture("player_box"), pbp)
    assert out.height == _fixture("player_box").height
    assert out["sc_ast"].null_count() == out.height and out["sc_pts"].null_count() == out.height
    # the team box still counts (an assist read from the text alone)
    team = team_box_with_second_chance(_fixture("team_box"), pbp)
    assert team["sc_pts"].to_list() == [HAND_TEAMS[t]["sc_pts"] for t in team["team_id"]]


def test_the_offense_id_follows_the_frame_team_id_dtype():
    """2004-2008 pbp ids are Int64: the offense id keeps one dtype with team_id in the frame."""
    pbp = _fixture("pbp").with_columns(pl.col("team_id").cast(pl.Int64))
    assert pbp_with_second_chance(pbp).schema["offense_team_id"] == pl.Int64


def test_a_passer_column_the_writer_padded_null_still_ships_null_player_columns(tmp_path):
    """A rebuilt 2004 / 2005 pbp goes through io.write_dataset, which pads athlete_id_2 as a typed null."""
    from wbb_data_build.config import REGISTRY
    from wbb_data_build.io import write_dataset

    pbp = pbp_with_second_chance(_fixture("pbp").drop("athlete_id_2"))
    write_dataset(pbp, REGISTRY["pbp"], 2025, base=tmp_path)
    written = pl.read_parquet(tmp_path / "pbp" / "parquet" / "play_by_play_2025.parquet")
    assert written["athlete_id_2"].null_count() == written.height  # padded, not absent
    out = player_box_season_postprocess(_fixture("player_box"), base=tmp_path)
    assert out.height == _fixture("player_box").height
    assert out["sc_pts"].null_count() == out.height and out["sc_ast"].null_count() == out.height


def test_a_boxed_player_without_events_is_zero_when_the_plays_name_players(base):
    out = player_box_season_postprocess(_fixture("player_box"), base=base)
    named = out.filter(pl.col("athlete_id").is_not_null())
    assert named["sc_pts"].null_count() == 0
    assert (named["sc_pts"] == 0).sum() > 0
