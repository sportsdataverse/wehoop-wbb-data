"""build_season fails loudly: a failed game, or a season with nothing built, writes nothing.

The per-game tests build the real 2025 fixture games under ``tests/fixtures/raw`` (see
``tests/fixtures/README.md``); the failures are injected at the reshaper.
"""

from pathlib import Path

import polars as pl
import pytest
from wbb_data_build import cli, reshapers
from wbb_data_build.build import SeasonBuildError, build_season

RAW = Path(__file__).parent.parent / "fixtures" / "raw"
GAMES = (401700473, 401700474, 401700475)


def _empty_schedule(root: Path) -> None:
    sched = root / "wbb" / "schedules" / "parquet"
    sched.mkdir(parents=True)
    pl.DataFrame({"game_id": [1, 2], "game_json": [False, False]}).write_parquet(
        sched / "wbb_schedule_2025.parquet"
    )


def test_no_listed_games_raises_without_allow_empty(tmp_path):
    _empty_schedule(tmp_path)
    with pytest.raises(SeasonBuildError, match="no game_json games"):
        build_season("team_box", 2025, base=tmp_path / "out", raw_root=tmp_path)
    assert not (tmp_path / "out").exists()


def test_build_empty_season_returns_empty(tmp_path):
    # schedule with no game_json==True rows -> season_game_ids empty -> early return, no reshaper needed
    _empty_schedule(tmp_path)
    out = build_season("team_box", 2025, base=tmp_path / "out", raw_root=tmp_path, allow_empty=True)
    assert out.height == 0
    assert not (tmp_path / "out").exists()  # nothing written on empty season


def test_build_refuses_withdrawn_player_season_stats(tmp_path):
    # 2006-09 hold ESPN career totals and were withdrawn; a backfill must not republish them.
    with pytest.raises(ValueError, match="2010 floor"):
        build_season("player_season_stats", 2009, base=tmp_path / "out", raw_root=tmp_path)
    assert not (tmp_path / "out").exists()


def test_one_failed_game_fails_the_season_and_writes_nothing(tmp_path, monkeypatch):
    real = reshapers.RESHAPERS["pbp"]

    def flaky(final, *, season, game_id):
        if game_id == GAMES[1]:
            raise RuntimeError("boom")
        return real(final, season=season, game_id=game_id)

    monkeypatch.setitem(reshapers.RESHAPERS, "pbp", flaky)
    with pytest.raises(SeasonBuildError, match=rf"1/3 games failed.*{GAMES[1]}"):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=RAW, allow_empty=True)
    assert not (tmp_path / "out").exists()


def test_a_keyword_the_locked_sdv_py_lacks_fails_the_season(tmp_path, monkeypatch):
    """The stale-lock failure: every game raises TypeError, which used to log and ship nothing green."""
    monkeypatch.setenv(reshapers.EVENT_ORDER_ENV, "1")

    def old_helper(final):  # an sdv-py before #1482: no order_repairs keyword
        raise AssertionError("not reached")

    monkeypatch.setattr(reshapers, "helper_wbb_play_by_play", old_helper)
    with pytest.raises(SeasonBuildError, match=r"3/3 games failed.*TypeError"):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=RAW)
    assert not (tmp_path / "out").exists()


def test_listed_games_that_reshape_to_nothing_fail_the_season(tmp_path, monkeypatch):
    monkeypatch.setitem(
        reshapers.RESHAPERS, "pbp", lambda final, *, season, game_id: pl.DataFrame()
    )
    with pytest.raises(SeasonBuildError, match="0 of 3 listed games"):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=RAW, allow_empty=True)
    assert not (tmp_path / "out").exists()


def test_cli_exits_non_zero_on_a_failed_season(tmp_path, monkeypatch):
    def broken(final, *, season, game_id):
        raise ValueError("bad payload")

    monkeypatch.setitem(reshapers.RESHAPERS, "pbp", broken)
    rc = cli.main(
        ["--dataset", "pbp", "-s", "2025", "-e", "2025", "--base", str(tmp_path / "out"),
         "--raw-root", str(RAW), "--allow-empty"]
    )  # fmt: skip
    assert rc == cli.BUILD_FAILED_RC != 0


def test_cli_allow_empty_reaches_the_build(monkeypatch):
    seen = {}

    def fake(dataset, season, **kw):
        seen.update(kw)
        return pl.DataFrame()

    monkeypatch.setattr(cli, "build_season", fake)
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025", "--allow-empty"]) == 0
    assert seen["allow_empty"] is True
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025"]) == 0
    assert seen["allow_empty"] is False


def test_the_daily_processor_passes_allow_empty():
    script = (
        Path(__file__).resolve().parents[2] / "scripts" / "daily_wbb_data_processor.sh"
    ).read_text(encoding="utf-8")
    assert '-s "$i" -e "$i" --allow-empty $pub' in script
