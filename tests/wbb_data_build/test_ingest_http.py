"""HTTP ingest mode: raw_root as the raw.githubusercontent base URL.

The 58GB wehoop-wbb-raw repo cannot be checked out in CI, so ingest mirrors
what the R pipeline always did — per-file HTTP reads — with a per-run local
cache. Tests are hermetic: the transport (``ingest._http_get_bytes``) is
monkeypatched to serve the committed fixture bytes.
"""

import json
from pathlib import Path

import pytest
from wbb_data_build import ingest

FX = Path(__file__).parent.parent / "fixtures"
BASE = "https://raw.example.test/wehoop-wbb-raw/main"


def _fake_transport(monkeypatch, mapping):
    def fake(url):
        return mapping.get(url)

    monkeypatch.setattr(ingest, "_http_get_bytes", fake)


def test_read_final_http_fetches_and_caches(monkeypatch, tmp_path):
    monkeypatch.setenv("WEHOOP_WBB_CACHE", str(tmp_path / "cache"))
    body = (FX / "raw" / "wbb" / "json" / "final" / "401700473.json").read_bytes()
    _fake_transport(monkeypatch, {f"{BASE}/wbb/json/final/401700473.json": body})
    d = ingest.read_final(401700473, raw_root=BASE)
    assert d["header"]["id"] == "401700473"
    # second read must hit the cache (transport now returns None for everything)
    _fake_transport(monkeypatch, {})
    assert ingest.read_final(401700473, raw_root=BASE)["header"]["id"] == "401700473"


def test_read_final_http_missing_returns_none(monkeypatch, tmp_path):
    monkeypatch.setenv("WEHOOP_WBB_CACHE", str(tmp_path / "cache"))
    _fake_transport(monkeypatch, {})
    assert ingest.read_final(999, raw_root=BASE) is None


def test_season_game_ids_http(monkeypatch, tmp_path):
    monkeypatch.setenv("WEHOOP_WBB_CACHE", str(tmp_path / "cache"))
    body = (FX / "raw" / "wbb" / "schedules" / "parquet" / "wbb_schedule_2025.parquet").read_bytes()
    _fake_transport(monkeypatch, {f"{BASE}/wbb/schedules/parquet/wbb_schedule_2025.parquet": body})
    # HTTP mode must be indistinguishable from the disk mode (same rows, same order).
    assert ingest.season_game_ids(2025, raw_root=BASE) == ingest.season_game_ids(
        2025, raw_root=FX / "raw"
    )
    assert sorted(ingest.season_game_ids(2025, raw_root=BASE)) == [
        401700473,
        401700474,
        401700475,
    ]


def test_season_ids_http_200_with_a_non_parquet_body_raise_raw_fetch_error(monkeypatch):
    _fake_transport(monkeypatch, {f"{BASE}/wbb/schedules/parquet/wbb_schedule_2025.parquet": b"<html>oops</html>"})
    with pytest.raises(ingest.RawFetchError, match="not readable parquet"):
        ingest.season_game_ids(2025, raw_root=BASE)


def test_season_game_ids_http_missing_schedule(monkeypatch, tmp_path):
    _fake_transport(monkeypatch, {})  # a 404 on the schedule is not "no games"
    with pytest.raises(ingest.RawFetchError, match="missing or unreadable"):
        ingest.season_game_ids(1999, raw_root=BASE)
    with pytest.raises(ingest.RawFetchError, match="missing or unreadable"):
        ingest.season_completed_game_ids(1999, raw_root=BASE)
    assert ingest.schedule_listing(1999, raw_root=BASE) == (None, False)


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]", b'{"nope": 1}'])
def test_season_dir_ids_http_unparseable_tree_raises(monkeypatch, body):
    _fake_transport(monkeypatch, {f"{_TREES}wbb/team_rosters/json/2026": body})
    with pytest.raises(ingest.RawFetchError, match="git tree listing"):
        ingest.season_dir_ids("team_rosters", 2026, raw_root=BASE)


_TREES = "https://api.github.com/repos/sportsdataverse/wehoop-wbb-raw/git/trees/main:"


def test_season_dir_ids_http_trees_api(monkeypatch, tmp_path):
    tree = [{"path": "197.json"}, {"path": "2429.json"}, {"path": "README.md"}]
    listing = json.dumps({"tree": tree, "truncated": False})
    _fake_transport(monkeypatch, {f"{_TREES}wbb/team_rosters/json/2026": listing.encode()})
    assert ingest.season_dir_ids("team_rosters", 2026, raw_root=BASE) == [197, 2429]


def test_season_dir_ids_http_lists_past_1000(monkeypatch, tmp_path):
    # The contents API stops at 1,000 entries; player_season_stats 2027 has 6,303.
    tree = [{"path": f"{4_000_000 + i}.json"} for i in range(6303)]
    listing = json.dumps({"tree": tree, "truncated": False})
    _fake_transport(monkeypatch, {f"{_TREES}wbb/player_season_stats/json/2027": listing.encode()})
    assert len(ingest.season_dir_ids("player_season_stats", 2027, raw_root=BASE)) == 6303


def test_season_dir_ids_http_truncated_tree_raises(monkeypatch, tmp_path):
    import pytest

    listing = json.dumps({"tree": [{"path": "1.json"}], "truncated": True})
    _fake_transport(monkeypatch, {f"{_TREES}wbb/team_rosters/json/2026": listing.encode()})
    with pytest.raises(RuntimeError, match="truncated"):
        ingest.season_dir_ids("team_rosters", 2026, raw_root=BASE)


class _Resp:
    def __init__(self, status, headers=None, body=b"", text=""):
        self.status_code, self.headers, self.content, self.text = status, headers or {}, body, text


def _serve(monkeypatch, seq):
    """requests.get serves ``seq`` in order (a response, or an exception to raise); sleeps are recorded."""
    import requests

    calls, sleeps = [], []
    it = iter(seq)

    def fake_get(url, **kw):
        calls.append(url)
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr("time.sleep", sleeps.append)
    return calls, sleeps


def test_http_get_retries_429_5xx_resets_and_rate_limit_403_then_succeeds(monkeypatch):
    import requests

    calls, sleeps = _serve(
        monkeypatch,
        [
            _Resp(429),
            _Resp(503),
            requests.exceptions.ChunkedEncodingError("reset"),
            _Resp(403, {"X-RateLimit-Remaining": "0"}),
            _Resp(200, body=b"ok"),
        ],
    )
    assert ingest._http_get_bytes("https://x.test/a") == b"ok"
    assert len(calls) == 5 and len(sleeps) == 4


def test_http_get_throttled_read_outlasts_five_429s(monkeypatch):
    # Daily runs 51580095510 and 51607116741 (2026-12-24): one or two of 2,622 games got five 429s in a
    # row while every other read passed, and the whole season went unpublished.
    monkeypatch.setattr(ingest, "_throttle_extra_used", 0)
    calls, sleeps = _serve(monkeypatch, [_Resp(429)] * 7 + [_Resp(200, body=b"ok")])
    assert ingest._http_get_bytes("https://x.test/a") == b"ok"
    assert len(calls) == 8
    assert all(b <= s <= 1.5 * b for s, b in zip(sleeps, [2, 4, 8, 16, 32, 60, 60], strict=True))


def test_http_get_throttled_read_still_fails_in_the_end(monkeypatch):
    monkeypatch.setattr(ingest, "_throttle_extra_used", 0)
    calls, _ = _serve(monkeypatch, [_Resp(429)] * ingest._THROTTLE_ATTEMPTS)
    with pytest.raises(ingest.RawFetchError, match=r"after 10 attempts \(last: 429\)"):
        ingest._http_get_bytes("https://x.test/a")
    assert len(calls) == ingest._THROTTLE_ATTEMPTS


def test_http_get_throttle_budget_bounds_a_full_block(monkeypatch):
    monkeypatch.setattr(ingest, "_throttle_extra_used", ingest._THROTTLE_EXTRA_BUDGET - 1)
    calls, _ = _serve(monkeypatch, [_Resp(429)] * 20)
    for expected in (ingest._RETRY_ATTEMPTS + 1, 2 * ingest._RETRY_ATTEMPTS + 1):
        with pytest.raises(ingest.RawFetchError, match="last: 429"):
            ingest._http_get_bytes("https://x.test/a")
        assert len(calls) == expected


def test_http_get_404_is_none_without_retry(monkeypatch):
    calls, sleeps = _serve(monkeypatch, [_Resp(404)])
    assert ingest._http_get_bytes("https://x.test/a") is None
    assert len(calls) == 1 and sleeps == []


def test_http_get_exhausted_retries_raise_not_none(monkeypatch):
    calls, _ = _serve(monkeypatch, [_Resp(503)] * ingest._RETRY_ATTEMPTS)
    with pytest.raises(ingest.RawFetchError, match="failed after"):
        ingest._http_get_bytes("https://x.test/a")
    assert len(calls) == ingest._RETRY_ATTEMPTS


def test_http_get_a_plain_403_or_401_raises_at_once(monkeypatch):
    calls, _ = _serve(monkeypatch, [_Resp(403, text="forbidden"), _Resp(401)])
    with pytest.raises(ingest.RawFetchError, match="HTTP 403"):
        ingest._http_get_bytes("https://x.test/a")
    with pytest.raises(ingest.RawFetchError, match="HTTP 401"):
        ingest._http_get_bytes("https://x.test/b")
    assert len(calls) == 2


def test_http_get_honours_retry_after_but_caps_it(monkeypatch):
    _, sleeps = _serve(
        monkeypatch,
        [
            _Resp(429, {"Retry-After": "30"}),
            _Resp(429, {"Retry-After": "99999"}),
            _Resp(200, body=b"x"),
        ],
    )
    assert ingest._http_get_bytes("https://x.test/a") == b"x"
    assert sleeps == [30.0, ingest._RETRY_AFTER_CAP]
