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


_UPLOAD = ["release", "upload", "t", "d/f.csv", "--repo", "o/r", "--clobber"]


class _GitHub:
    """Answers ``gh`` from a list of upload errors (None = it landed) and the unfinished assets."""

    def __init__(self, monkeypatch, errors, stuck=()):
        self.errors, self.stuck = iter(errors), dict(stuck)
        self.asked, self.slept = [], []
        monkeypatch.setattr(publish.subprocess, "run", self.run)
        monkeypatch.setattr(publish.time, "sleep", self.slept.append)

    def run(self, cmd, **_kwargs):
        out = ""
        if cmd[1] == "release":
            self.asked.append(cmd)
            if error := next(self.errors):
                raise subprocess.CalledProcessError(1, cmd, "", error)
        elif "DELETE" in cmd:
            del self.stuck[cmd[-1].rsplit("/", 1)[1]]
        elif "--paginate" in cmd:
            out = "".join(f"{i}\t{n}\n" for i, n in self.stuck.items())
        else:
            out = "357060675\n"
        return subprocess.CompletedProcess(cmd, 0, out, "")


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
    gh = _GitHub(monkeypatch, [error] * 3)
    with pytest.raises(subprocess.CalledProcessError):
        publish._gh(args)
    assert gh.asked == [["gh", *args]] * tries
    assert gh.slept == list(publish._UPLOAD_RETRY_WAITS)[: tries - 1]


def test_an_upload_that_lands_on_the_second_try_counts(monkeypatch):
    gh = _GitHub(monkeypatch, ["HTTP 502", None])
    publish._gh(_UPLOAD)
    assert gh.asked == [["gh", *_UPLOAD]] * 2


def test_a_half_uploaded_asset_is_cleared_before_the_repeat(monkeypatch):
    gh = _GitHub(monkeypatch, ["already_exists", None], stuck={"1": "f.csv", "2": "g.csv"})
    publish._gh(_UPLOAD)
    assert gh.stuck == {"2": "g.csv"}  # another file's asset is not this upload's to delete
    assert len(gh.asked) == 2 and gh.slept == []
