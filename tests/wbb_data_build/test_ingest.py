from datetime import datetime, timezone

import polars as pl
import pytest
from wbb_data_build import ingest


def test_read_final_missing_returns_none(tmp_path):
    assert ingest.read_final(999, raw_root=tmp_path) is None


def test_season_game_ids_filters_game_json(tmp_path):
    sched_dir = tmp_path / "wbb" / "schedules" / "parquet"
    sched_dir.mkdir(parents=True)
    pl.DataFrame({"game_id": [1, 2, 3], "game_json": [True, False, True]}).write_parquet(
        sched_dir / "wbb_schedule_2025.parquet"
    )
    assert ingest.season_game_ids(2025, raw_root=tmp_path) == [1, 3]


class _FakeResp:
    def __init__(self, status, content=b"", headers=None):
        self.status_code = status
        self.content = content
        self.headers = headers or {}


def _patch_http(monkeypatch, responses):
    """requests.get returns the scripted responses in order; records sleeps."""
    import requests

    calls = {"urls": [], "sleeps": []}
    seq = iter(responses)
    monkeypatch.setattr(
        requests, "get", lambda url, **kw: (calls["urls"].append(url), next(seq))[1]
    )
    import time

    monkeypatch.setattr(time, "sleep", lambda s: calls["sleeps"].append(s))
    return calls


def test_http_get_bytes_retries_throttling_then_succeeds(monkeypatch):
    """A 429 is throttling, not absence -- the original any-non-200 -> None
    silently compiled throttled seasons to ~40 games."""
    calls = _patch_http(
        monkeypatch,
        [_FakeResp(429, headers={"Retry-After": "0"}), _FakeResp(503), _FakeResp(200, b"body")],
    )

    assert ingest._http_get_bytes("https://raw.example/x.json") == b"body"
    assert len(calls["urls"]) == 3
    assert len(calls["sleeps"]) == 2


def test_http_get_bytes_404_is_immediate_none(monkeypatch):
    calls = _patch_http(monkeypatch, [_FakeResp(404)])

    assert ingest._http_get_bytes("https://raw.example/x.json") is None
    assert len(calls["urls"]) == 1  # genuinely absent: no retry
    assert calls["sleeps"] == []


def test_http_get_bytes_gives_up_after_exhausting_retries(monkeypatch):
    calls = _patch_http(monkeypatch, [_FakeResp(429)] * ingest._RETRY_ATTEMPTS)

    with pytest.raises(ingest.RawFetchError):  # a failed fetch is never "absent"
        ingest._http_get_bytes("https://raw.example/x.json")
    assert len(calls["urls"]) == ingest._RETRY_ATTEMPTS


def test_season_ids_raise_on_a_missing_schedule_never_empty(tmp_path):
    (tmp_path / "wbb").mkdir()
    for fn in (ingest.season_game_ids, ingest.season_completed_game_ids):
        with pytest.raises(ingest.RawFetchError):
            fn(2025, raw_root=tmp_path)
    assert ingest.schedule_listing(2025, raw_root=tmp_path) == (None, False)


def test_a_corrupt_or_non_parquet_schedule_raises_raw_fetch_error(tmp_path):
    d = tmp_path / "wbb" / "schedules" / "parquet"
    d.mkdir(parents=True)
    (d / "wbb_schedule_2025.parquet").write_bytes(b"<html>not parquet</html>")
    for fn in (ingest.season_game_ids, ingest.season_completed_game_ids):
        with pytest.raises(ingest.RawFetchError, match="not readable parquet"):
            fn(2025, raw_root=tmp_path)
    with pytest.raises(ingest.RawFetchError):
        ingest.schedule_listing(2025, raw_root=tmp_path)


def _sched(root, rows):
    d = root / "wbb" / "schedules" / "parquet"
    d.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows).write_parquet(d / "wbb_schedule_2025.parquet")


NOW = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("rows", "ok"),
    [
        # October: nothing completed yet, games in the future
        ({"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [False, False],
          "start_date": ["2026-11-02T17:00Z", "2026-11-03T17:00Z"]}, True),
        # January outage: completed games started long ago, every game_json False
        ({"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [True, False],
          "start_date": ["2026-01-02T17:00Z", "2026-01-16T17:00Z"]}, False),
        # only recent starts (within 36 h) with a completed game: plausible (the scraper has not run yet)
        ({"game_id": [1], "game_json": [False], "status_type_completed": [True],
          "start_date": ["2026-01-14T17:00Z"]}, True),
        # an unknown start counts as started
        ({"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [True, False],
          "start_date": [None, "2026-01-16T17:00Z"]}, False),
        # a game completed 10 h ago plus an old game that never finished: only COMPLETED games
        # count, so this is plausible (the scraper has not run yet), not an outage
        ({"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [True, False],
          "start_date": ["2026-01-15T02:00Z", "2026-01-10T17:00Z"]}, True),
        # exactly 36 h ago: not "more than" 36 h, so plausible; one minute older is an outage
        ({"game_id": [1], "game_json": [False], "status_type_completed": [True],
          "start_date": ["2026-01-14T00:00Z"]}, True),
        ({"game_id": [1], "game_json": [False], "status_type_completed": [True],
          "start_date": ["2026-01-13T23:59Z"]}, False),
        # no completed game at all: plausible whatever the starts
        ({"game_id": [1], "game_json": [False], "status_type_completed": [False],
          "start_date": ["2025-11-02T17:00Z"]}, True),
        # start dates with seconds (and fractions) parse: an off-season listing stays plausible
        ({"game_id": [1, 2], "game_json": [False, False], "status_type_completed": [True, False],
          "start_date": ["2026-01-14T17:00:00Z", "2026-01-14T18:00:00.000Z"]}, True),
        # ... and an old completed game with seconds is still an outage
        ({"game_id": [1], "game_json": [False], "status_type_completed": [True],
          "start_date": ["2026-01-02T17:00:00Z"]}, False),
        # no Boolean column: the status_type_name fallback finds the old final, so an outage
        ({"game_id": [1], "game_json": [False], "status_type_name": ["STATUS_FINAL"],
          "start_date": ["2026-01-02T17:00Z"]}, False),
        # no Boolean column and every game postponed: nothing completed, plausible
        ({"game_id": [1], "game_json": [False], "status_type_name": ["STATUS_POSTPONED"],
          "start_date": ["2026-01-02T17:00Z"]}, True),
    ],
)  # fmt: skip
def test_schedule_listing_empty_is_plausible_only_off_season(tmp_path, rows, ok):
    _sched(tmp_path, rows)
    assert ingest.schedule_listing(2025, raw_root=tmp_path, now=NOW) == ([], ok)


def test_schedule_listing_without_start_dates_but_completed_games_is_an_outage(tmp_path):
    _sched(tmp_path, {"game_id": [1], "game_json": [False], "status_type_completed": [True]})
    assert ingest.schedule_listing(2025, raw_root=tmp_path, now=NOW) == ([], False)
