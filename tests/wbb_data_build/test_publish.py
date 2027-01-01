import subprocess
from pathlib import Path

import polars as pl
import pytest
from wbb_data_build import io, publish
from wbb_data_build.config import REGISTRY

#: release metadata sidecars -- asserted separately, not a data asset
SIDECARS = ("timestamp.", "package_function.")


def test_publish_uploads_each_file_with_clobber(tmp_path):
    spec = REGISTRY["team_box"]
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    calls = []
    res = publish.publish_dataset(
        spec,
        2025,
        base=tmp_path,
        runner=lambda args: calls.append(args),
        exists_check=lambda tag, repo: True,  # release already exists
    )
    uploads = [
        c
        for c in calls
        if c[:2] == ["release", "upload"] and not Path(c[3]).name.startswith(SIDECARS)
    ]
    assert len(uploads) == 3  # parquet + rds + csv (rds is the R loader's read path)
    assert all("--clobber" in c for c in uploads)
    assert res["tag"] == spec.tag


def test_publish_creates_release_when_missing(tmp_path):
    spec = REGISTRY["team_box"]
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    calls = []
    publish.publish_dataset(
        spec,
        2025,
        base=tmp_path,
        runner=lambda args: calls.append(args),
        exists_check=lambda tag, repo: False,
    )
    assert any(c[:2] == ["release", "create"] for c in calls)


def test_gh_release_exists_true_on_zero_exit(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    assert publish._gh_release_exists("tag", "repo") is True


def test_gh_release_exists_false_on_genuine_not_found(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="gh: Not Found (HTTP 404)")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    assert publish._gh_release_exists("tag", "repo") is False


def test_gh_release_exists_does_not_ask_gh_release_view(monkeypatch):
    # at the request limit `gh release view` says "release not found" of a release that exists
    def fake_run(args, **kwargs):
        err = (
            "release not found"
            if args[1] == "release"
            else "gh: API rate limit exceeded (HTTP 403)"
        )
        return subprocess.CompletedProcess(args, 1, stdout="", stderr=err)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="rate limit"):
        publish._gh_release_exists("tag", "repo")


def test_gh_release_exists_raises_loudly_on_other_failure(monkeypatch):
    # Regression: a rate-limit / auth / network failure must never be read as
    # "release missing" -- that's the 2026-08-23 incident (fail-open crashed
    # a backfill mid-publish because `gh release create` ran on a live tag).
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="API rate limit exceeded")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="rate limit"):
        publish._gh_release_exists("tag", "repo")


def test_publish_tolerates_create_race(tmp_path):
    # exists() said missing, but the injected runner's create call races
    # against a concurrent creator and gh reports "already exists" -- the
    # publish must continue (log + proceed to upload), not crash.
    spec = REGISTRY["team_box"]
    io.write_dataset(pl.DataFrame({"game_id": [1]}), spec, 2025, base=tmp_path)
    calls = []

    def runner(args):
        calls.append(args)
        if args[:2] == ["release", "create"]:
            raise subprocess.CalledProcessError(1, args, stderr="already exists")

    res = publish.publish_dataset(
        spec,
        2025,
        base=tmp_path,
        runner=runner,
        exists_check=lambda tag, repo: False,
    )
    uploads = [
        c
        for c in calls
        if c[:2] == ["release", "upload"] and not Path(c[3]).name.startswith(SIDECARS)
    ]
    assert len(uploads) == 3
    assert res["uploaded"] == 3


_UPLOAD = ["release", "upload", "t", "f.csv", "--repo", "o/r", "--clobber"]


@pytest.mark.parametrize(
    "args, error, tries",
    [
        (_UPLOAD, "HTTP 500 (https://api.github.com/repos/o/r/releases/assets/977485192)", 3),
        (_UPLOAD, "gh: API rate limit exceeded for user ID 1. (HTTP 403)", 1),
        (["release", "create", "t", "--repo", "o/r"], "HTTP 502", 1),
    ],
)
def test_only_an_uploads_server_error_is_repeated(monkeypatch, args, error, tries):
    """--clobber deletes first: on 2026-12-31 one 500 left a WNBA file off its release."""
    asked, slept = [], []

    def run(cmd, **_kwargs):
        asked.append(cmd)
        raise subprocess.CalledProcessError(1, cmd, "", error)

    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish.time, "sleep", slept.append)
    with pytest.raises(subprocess.CalledProcessError):
        publish._gh(args)
    assert len(asked) == tries
    assert slept == list(publish._UPLOAD_RETRY_WAITS)[: tries - 1]


def test_an_upload_that_lands_on_the_second_try_counts(monkeypatch):
    answers = iter(["HTTP 502", None])

    def run(cmd, **_kwargs):
        error = next(answers)
        if error:
            raise subprocess.CalledProcessError(1, cmd, "", error)
        return subprocess.CompletedProcess(cmd, 0, None, "")

    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)
    publish._gh(_UPLOAD)
    assert next(answers, "spent") == "spent"
