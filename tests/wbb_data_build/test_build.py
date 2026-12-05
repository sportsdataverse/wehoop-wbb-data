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


@pytest.mark.parametrize("dataset", ["pbp", "team_box", "player_box"])
def test_build_refuses_seasons_before_espn_has_game_payloads(tmp_path, dataset):
    # 2001-2003 list games whose payloads reshape to nothing; the floor names the cause up front.
    with pytest.raises(ValueError, match="2004 floor"):
        build_season(dataset, 2003, base=tmp_path / "out", raw_root=tmp_path)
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
        return pl.DataFrame({"x": [1]})

    monkeypatch.setattr(cli, "build_season", fake)
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025", "--allow-empty"]) == 0
    assert seen["allow_empty"] is True
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025"]) == 0
    assert seen["allow_empty"] is False


def test_an_absent_schedule_fails_even_with_allow_empty(tmp_path):
    (tmp_path / "wbb").mkdir()  # a raw root with no schedule for the season
    with pytest.raises(SeasonBuildError, match="schedule could not be read"):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=tmp_path, allow_empty=True)
    assert not (tmp_path / "out").exists()


def test_an_unreadable_http_schedule_fails_even_with_allow_empty(tmp_path, monkeypatch):
    """A 429/5xx past the retries is not an off-season date."""
    from wbb_data_build import ingest

    monkeypatch.setattr(ingest, "_http_get_bytes", lambda url: None)
    with pytest.raises(SeasonBuildError, match="schedule could not be read"):
        build_season(
            "pbp", 2025, base=tmp_path / "out", raw_root="https://example.invalid", allow_empty=True
        )
    assert not (tmp_path / "out").exists()


def test_a_listed_game_without_a_readable_payload_fails_the_season(tmp_path, monkeypatch):
    from wbb_data_build import ingest

    real = ingest.read_final

    def flaky(gid, **kw):  # GAMES[1]'s payload is truncated / past the retries
        return None if int(gid) == GAMES[1] else real(gid, **kw)

    monkeypatch.setattr(ingest, "read_final", flaky)
    with pytest.raises(
        SeasonBuildError, match=rf"1/3 games failed.*{GAMES[1]} \(payload absent or unreadable\)"
    ):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=RAW, allow_empty=True)
    assert not (tmp_path / "out").exists()


def test_cli_range_runs_on_past_any_failure_and_still_checks_the_release(monkeypatch):
    """A write/publish error fails its season only; the release check runs; the exit is the failure."""
    built, checked = [], []

    def fake(dataset, season, **kw):
        built.append(season)
        if season == 2024:
            raise OSError("disk full")
        if season == 2025:
            raise SeasonBuildError("1/2 games failed")
        return pl.DataFrame({"x": [1]})

    def gap(spec):
        checked.append(spec)
        raise cli.publish.SeasonGapError("release has a hole at 2024")

    monkeypatch.setattr(cli, "build_season", fake)
    monkeypatch.setattr(cli.publish, "check_release_contiguous", gap)
    rc = cli.main(["--dataset", "pbp", "-s", "2023", "-e", "2026", "--publish"])
    assert built == [2023, 2024, 2025, 2026]
    assert len(checked) == 1
    assert rc == cli.BUILD_FAILED_RC


def test_cli_gap_alone_is_gap_rc(monkeypatch):
    def gap(spec):
        raise cli.publish.SeasonGapError("hole")

    monkeypatch.setattr(cli, "build_season", lambda dataset, season, **kw: pl.DataFrame({"x": [1]}))
    monkeypatch.setattr(cli.publish, "check_release_contiguous", gap)
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025", "--publish"]) == cli.GAP_RC


def test_cli_a_range_that_built_nothing_is_nothing_built_rc(monkeypatch):
    """An allowed-empty season wrote nothing: the tree keeps the previous run's file, so the
    daily must be told (rc 4) and keep wp_enrich / shots off it, without going red."""
    monkeypatch.setattr(cli, "build_season", lambda dataset, season, **kw: pl.DataFrame())
    monkeypatch.setattr(cli, "_empty_is_expected", lambda dataset, season, raw_root: True)
    assert (
        cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025", "--allow-empty"])
        == cli.NOTHING_BUILT_RC
        == 4
    )


def test_cli_one_built_season_is_success(monkeypatch):
    frames = {2024: pl.DataFrame(), 2025: pl.DataFrame({"x": [1]})}
    monkeypatch.setattr(cli, "build_season", lambda dataset, season, **kw: frames[season])
    monkeypatch.setattr(cli, "_empty_is_expected", lambda dataset, season, raw_root: True)
    assert cli.main(["--dataset", "pbp", "-s", "2024", "-e", "2025", "--allow-empty"]) == 0


def test_cli_a_gap_with_nothing_built_fails(monkeypatch):
    def gap(spec):
        raise cli.publish.SeasonGapError("hole")

    monkeypatch.setattr(cli, "build_season", lambda dataset, season, **kw: pl.DataFrame())
    monkeypatch.setattr(cli, "_empty_is_expected", lambda dataset, season, raw_root: True)
    monkeypatch.setattr(cli.publish, "check_release_contiguous", gap)
    rc = cli.main(["--dataset", "shots", "-s", "2025", "-e", "2025", "--publish", "--allow-empty"])
    assert rc == cli.BUILD_FAILED_RC


def _schedule(root: Path, flags: list[bool]) -> None:
    sched = root / "wbb" / "schedules" / "parquet"
    sched.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"game_id": list(range(1, len(flags) + 1)), "game_json": flags}).write_parquet(
        sched / "wbb_schedule_2025.parquet"
    )


@pytest.mark.parametrize("dataset", ["pbp", "team_box", "player_box", "schedules", "shots", "player_core", "game_rosters"])
def test_cli_an_empty_build_is_rc4_only_when_the_schedule_lists_no_games(
    tmp_path, monkeypatch, dataset
):
    """rc 4 means "the schedule loaded and lists 0 game_json games", for season-level builders too."""
    monkeypatch.setattr(cli, "build_season", lambda d, s, **kw: pl.DataFrame())
    args = [
        "--dataset",
        dataset,
        "-s",
        "2025",
        "-e",
        "2025",
        "--raw-root",
        str(tmp_path),
        "--allow-empty",
    ]
    _schedule(tmp_path, [False, False])
    assert cli.main(args) == cli.NOTHING_BUILT_RC
    _schedule(
        tmp_path, [True, False]
    )  # listed games but 0 rows: a scraper/read problem, not off-season
    assert cli.main(args) == cli.BUILD_FAILED_RC


def test_cli_an_empty_season_level_build_without_allow_empty_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "build_season", lambda d, s, **kw: pl.DataFrame())
    _schedule(tmp_path, [False, False])
    args = ["--dataset", "game_rosters", "-s", "2025", "-e", "2025", "--raw-root", str(tmp_path)]
    assert cli.main(args) == cli.BUILD_FAILED_RC
    assert cli.main([*args, "--allow-empty"]) == cli.NOTHING_BUILT_RC


def test_cli_an_empty_build_with_an_unreadable_schedule_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "build_season", lambda d, s, **kw: pl.DataFrame())
    (tmp_path / "wbb").mkdir()
    rc = cli.main(
        [
            "--dataset",
            "schedules",
            "-s",
            "2025",
            "-e",
            "2025",
            "--raw-root",
            str(tmp_path),
            "--allow-empty",
        ]
    )
    assert rc == cli.BUILD_FAILED_RC


def test_a_failed_game_fetch_fails_the_season_and_skip_games_is_the_explicit_way_past(
    tmp_path, monkeypatch
):
    from wbb_data_build import ingest

    real = ingest.read_final

    def boom(gid, **kw):
        if int(gid) == GAMES[1]:
            raise ingest.RawFetchError("HTTP 503 after 5 attempts")
        return real(gid, **kw)

    monkeypatch.setattr(ingest, "read_final", boom)
    with pytest.raises(SeasonBuildError, match=str(GAMES[1])):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=RAW)
    out = build_season(
        "pbp", 2025, base=tmp_path / "out", raw_root=RAW, skip_games=frozenset({GAMES[1]})
    )
    assert out.height > 0 and GAMES[1] not in set(out["game_id"].cast(pl.Int64).to_list())
    # only the named game is let through
    with pytest.raises(SeasonBuildError):
        build_season(
            "pbp", 2025, base=tmp_path / "out2", raw_root=RAW, skip_games=frozenset({GAMES[0]})
        )


def test_cli_skip_games_reaches_the_build_and_is_off_by_default(monkeypatch):
    seen = []
    monkeypatch.setattr(
        cli,
        "build_season",
        lambda d, s, **kw: seen.append(kw["skip_games"]) or pl.DataFrame({"x": [1]}),
    )
    monkeypatch.delenv("SDV_WBB_SKIP_GAMES", raising=False)
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025"]) == 0
    assert cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025", "--skip-games", "7, 9"]) == 0
    assert seen == [frozenset(), frozenset({7, 9})]


def test_a_mid_season_outage_fails_even_with_allow_empty(tmp_path):
    """Every game_json False on a schedule with long-past completed games is an outage, not October."""
    sched = tmp_path / "wbb" / "schedules" / "parquet"
    sched.mkdir(parents=True)
    pl.DataFrame(
        {"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [True, False],
         "start_date": ["2025-01-02T17:00Z", "2025-01-03T17:00Z"]}
    ).write_parquet(sched / "wbb_schedule_2025.parquet")  # fmt: skip
    with pytest.raises(SeasonBuildError, match="scraper outage"):
        build_season("pbp", 2025, base=tmp_path / "out", raw_root=tmp_path, allow_empty=True)


def test_cli_an_outage_is_not_nothing_built(tmp_path):
    """The same schedule: pbp fails in build_season, and a season-level builder fails in the CLI check."""
    sched = tmp_path / "wbb" / "schedules" / "parquet"
    sched.mkdir(parents=True)
    pl.DataFrame(
        {"game_id": [1], "game_json": [False], "status_type_completed": [True],
         "start_date": ["2025-01-02T17:00Z"]}
    ).write_parquet(sched / "wbb_schedule_2025.parquet")  # fmt: skip
    for ds in ("pbp", "shots"):
        rc = cli.main(["--dataset", ds, "-s", "2025", "-e", "2025", "--raw-root", str(tmp_path),
                       "--base", str(tmp_path / "out"), "--allow-empty"])  # fmt: skip
        assert rc == cli.BUILD_FAILED_RC, ds


@pytest.mark.parametrize("bad", ["12,abc", "1_000", "-5", "0", "+7", "1.5", "٣"])
def test_cli_a_malformed_skip_games_names_the_variable(monkeypatch, capsys, bad):
    monkeypatch.setenv("SDV_WBB_SKIP_GAMES", bad)
    with pytest.raises(SystemExit) as exc:
        cli.main(["--dataset", "pbp", "-s", "2025", "-e", "2025"])
    assert exc.value.code == 2
    assert "SDV_WBB_SKIP_GAMES" in capsys.readouterr().err
