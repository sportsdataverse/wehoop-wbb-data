from pathlib import Path

import polars as pl
import pytest
from wbb_data_build import io
from wbb_data_build.config import REGISTRY


def test_write_dataset_emits_parquet_csv_and_manifest(tmp_path):
    df = pl.DataFrame({"game_id": [1, 2], "score": [70, 65]})
    spec = REGISTRY["team_box"]
    paths = io.write_dataset(df, spec, 2025, base=tmp_path)
    names = sorted(p.name for p in paths)
    assert names == ["team_box_2025.csv", "team_box_2025.parquet", "team_box_2025.rds"]
    assert (tmp_path / "team_box" / "parquet" / "team_box_2025.parquet").exists()
    assert (tmp_path / "team_box" / "csv" / "team_box_2025.csv").exists()
    manifest = tmp_path / "team_box" / "wbb_team_box_in_data_repo.csv"
    assert manifest.exists()
    m = pl.read_csv(manifest)
    assert m["season"].to_list() == [2025] and m["row_count"].to_list() == [2]


def test_manifest_upsert_replaces_same_season(tmp_path):
    spec = REGISTRY["team_box"]
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    io.write_dataset(pl.DataFrame({"game_id": [1, 2, 3]}), spec, 2025, base=tmp_path)
    m = pl.read_csv(tmp_path / "team_box" / "wbb_team_box_in_data_repo.csv")
    assert m.height == 1 and m["row_count"].to_list() == [3]


def test_parquet_write_options_shrink_the_full_season_pbp(tmp_path, monkeypatch):
    # NM-0206: play_by_play_2026 wrote 99.6 MiB at zstd 19 with polars' default row
    # groups; 1M-row groups + 16 MiB data pages write it at 93.0 MiB, identical data.
    seen = []
    real = pl.DataFrame.write_parquet
    monkeypatch.setattr(
        pl.DataFrame, "write_parquet", lambda self, f, **kw: seen.append(kw) or real(self, f, **kw)
    )
    df = pl.DataFrame({"game_id": [1, 2], "x": [1.5, 2.5]})
    paths = io.write_dataset(df, REGISTRY["pbp"], 2025, base=tmp_path)
    (path,) = [p for p in paths if p.suffix == ".parquet"]
    # parquet metadata does not record the zstd level, so assert what was asked for
    assert seen == [
        {
            "compression": "zstd",
            "compression_level": 19,
            "row_group_size": 1_000_000,
            "data_page_size": 16 * 1024 * 1024,
        }
    ]
    assert pl.read_parquet(path)["x"].to_list() == [1.5, 2.5]
    assert not list(path.parent.glob("*.tmp"))


def test_parquet_near_git_file_limit_is_written_with_a_warning(tmp_path, monkeypatch, caplog):
    # Owner (NM-0206/NM-0391): no size guard in the writer or the processor -- a large
    # file is written, and the processor's push is what fails if GitHub rejects it.
    monkeypatch.setattr(io, "GIT_FILE_WARN", 10)
    io.write_dataset(pl.DataFrame({"game_id": [1, 2, 3]}), REGISTRY["pbp"], 2025, base=tmp_path)
    pq = tmp_path / "pbp" / "parquet" / "play_by_play_2025.parquet"
    assert pl.read_parquet(pq)["game_id"].to_list() == [1, 2, 3]
    assert "within 10% of GitHub's 100 MiB file limit" in caplog.text


def test_interrupted_parquet_write_leaves_no_tmp_and_keeps_previous_file(tmp_path, monkeypatch):
    # *.tmp is gitignored too, but a crash mid-write must not leave a partial file
    spec = REGISTRY["pbp"]
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    pq = tmp_path / "pbp" / "parquet" / "play_by_play_2025.parquet"
    before = pq.read_bytes()

    def boom(self, f, **kw):
        Path(f).write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(pl.DataFrame, "write_parquet", boom)
    with pytest.raises(OSError, match="disk full"):
        io.write_dataset(pl.DataFrame({"game_id": [1, 2]}), spec, 2025, base=tmp_path)
    assert pq.read_bytes() == before
    assert not list(pq.parent.glob("*.tmp"))


def test_stale_tmp_from_a_killed_run_is_removed(tmp_path):
    spec = REGISTRY["pbp"]
    pq_dir = tmp_path / "pbp" / "parquet"
    pq_dir.mkdir(parents=True)
    stale = pq_dir / "play_by_play_2025.parquet.99999.tmp"
    stale.write_bytes(b"partial")
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    assert not stale.exists()
    assert (pq_dir / "play_by_play_2025.parquet").exists()
