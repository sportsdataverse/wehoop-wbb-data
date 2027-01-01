"""Release publishing -- per-file ``gh release upload --clobber`` (create-if-missing).

Port of the R ``sportsdataverse_save`` upload. Multi-asset globs silently drop
large files, so upload one file at a time. ``runner``/``exists_check`` are
injectable for hermetic tests.
"""

from __future__ import annotations

import gzip
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

import polars as pl
from sportsdataverse.release import upload_release_sidecars

from wbb_data_build import io as build_io
from wbb_data_build import publish_guard
from wbb_data_build._logging import get_logger, human_size
from wbb_data_build.config import DERIVED_DATASETS, FIRST_SEASON, PKG_FUNCTION, DatasetSpec

DEFAULT_REPO = "sportsdataverse/sportsdataverse-data"

#: Interior seasons a dataset's release is known to lack (measured on the releases 2026-11-13).
#: ``check_release_contiguous`` fails a publish run on any other hole (wehoop-wbb-data#44).
#: When one of these is filled, drop it here.
KNOWN_GAPS: dict[str, frozenset[int]] = {}  # every listed hole was filled 2026-11-13


class SeasonGapError(RuntimeError):
    """A release is missing an interior season that ``KNOWN_GAPS`` does not list."""


def _gh_release_assets(tag: str, repo: str) -> list[str]:
    proc = subprocess.run(
        ["gh", "release", "view", tag, "--repo", repo, "--json", "assets", "-q", ".assets[].name"],
        capture_output=True,
        text=True,
        check=True,
        timeout=120,  # a stalled gh must not hang the post-publish check
    )
    return proc.stdout.split()


def missing_interior_seasons(spec: DatasetSpec, asset_names: list[str]) -> list[int]:
    """Seasons between a dataset's first and last ``{stem}_{season}.parquet`` with no asset.

    A derived dataset is checked from its ``FIRST_SEASON``, not from the first file the release
    happens to hold. Seasons in ``KNOWN_GAPS`` don't count.
    """
    prefix, suffix = f"{spec.stem}_", ".parquet"
    seasons = {
        int(n[len(prefix) : -len(suffix)])
        for n in asset_names
        if n.startswith(prefix) and n.endswith(suffix) and n[len(prefix) : -len(suffix)].isdigit()
    }
    if not seasons:
        return []
    known = KNOWN_GAPS.get(spec.dataset, frozenset())
    first = FIRST_SEASON[spec.dataset] if spec.dataset in DERIVED_DATASETS else min(seasons)
    return sorted(set(range(first, max(seasons) + 1)) - seasons - known)


def check_release_contiguous(
    spec: DatasetSpec,
    repo: str = DEFAULT_REPO,
    *,
    lister: Callable[[str, str], list[str]] | None = None,
) -> None:
    """Raise :class:`SeasonGapError` when the release lacks an interior season.

    A season missing in the middle of a dataset's range ships silently: a
    multi-season load just returns fewer seasons. Run after a publish (the CLI
    does, unless ``--allow-gaps``).
    """
    missing = missing_interior_seasons(spec, (lister or _gh_release_assets)(spec.tag, repo))
    if missing:
        raise SeasonGapError(
            f"{spec.tag}: interior season(s) {missing} missing from the release "
            f"({spec.stem}_<season>.parquet). Backfill them, or add them to "
            "publish.KNOWN_GAPS with the reason."
        )
    log.info("%s: release seasons are contiguous", spec.tag)


# Win-probability contract for the pbp release asset. ``wp_enrich`` appends the
# two WP columns in place; a pbp parquet WITHOUT them is the un-enriched
# intermediate, and uploading it is exactly the 2026-07/08 strip incident (every
# nightly overwrote the enriched asset with the plain build, and the platform's
# WP page broke). The guard reads the FILE that would be uploaded -- not the
# frame that produced it -- so any caller, any code path, is covered.
WP_COLS = ("pregame_home_prob", "home_win_prob")
# Observed 2026-09-01 on the release: 2024/2025/2026 -- the only seasons still
# carrying the columns -- are 100% finite (0 nulls, 0 NaN; 2026 = 2,824,090
# plays); 2004/2008/2012/2015/2016/2020 had lost the columns entirely (the
# incident this guard exists to catch). Floor set just below the observed 1.0
# -- a real enrichment scores every play; a partial one is a bug, not a state.
WP_MIN_FINITE_RATE = 0.999

log = get_logger()


class UnenrichedPbpError(ValueError):
    """The pbp parquet about to be uploaded lacks (or barely carries) the WP columns."""


def assert_wp_enriched(
    parquet: Path,
    *,
    cols: tuple[str, ...] = WP_COLS,
    min_finite_rate: float = WP_MIN_FINITE_RATE,
) -> dict[str, float]:
    """Refuse a pbp parquet that is not WP-enriched; return the per-column finite rates.

    Checks the on-disk file (columns present, then the finite -- non-null AND
    non-NaN -- share of each WP column) so the assertion is on the OUTPUT that
    ships, never on which code path ran.

    Raises:
        UnenrichedPbpError: A WP column is missing, is not float-typed, or its
            finite rate is below ``min_finite_rate``.
    """
    lf = pl.scan_parquet(parquet)
    schema = lf.collect_schema()
    missing = [c for c in cols if c not in schema]
    if missing:
        raise UnenrichedPbpError(
            f"{parquet.name}: missing WP columns {missing} -- refusing to publish an "
            "un-enriched pbp asset (run wp_enrich first)"
        )
    # A numeric-looking STRING column ("0.62") casts cleanly to 0.62, so the
    # finite-rate check below would pass it and publish_dataset would upload a
    # string-typed WP column (the cast never touches the parquet). Reject the
    # native dtype first: a WP probability is a float column or it is wrong.
    mistyped = {c: str(schema[c]) for c in cols if not schema[c].is_float()}
    if mistyped:
        raise UnenrichedPbpError(
            f"{parquet.name}: WP columns are not float-typed: {mistyped} -- refusing to "
            "publish; a numeric string would satisfy the finite-rate floor while shipping "
            "a string column to consumers"
        )
    # is_finite: null -> null (dropped by sum), NaN and +/-inf -> False. strict=False
    # is belt-and-braces now that the dtype is proven numeric.
    counts = lf.select(
        pl.len().alias("_n"),
        *[pl.col(c).cast(pl.Float64, strict=False).is_finite().sum().alias(c) for c in cols],
    ).collect()
    n = int(counts["_n"][0])
    rates = {c: (int(counts[c][0]) / n if n else 0.0) for c in cols}
    low = {c: r for c, r in rates.items() if r < min_finite_rate}
    if low:
        raise UnenrichedPbpError(
            f"{parquet.name}: WP columns below the {min_finite_rate:.3f} finite-rate floor: "
            f"{ {c: round(r, 4) for c, r in low.items()} } over {n} plays -- refusing to publish"
        )
    return rates


#: Waits (seconds) before each repeat of a ``gh release upload`` that GitHub answered with a 5xx.
_UPLOAD_RETRY_WAITS = (5, 20)


def _clear_unfinished(tag: str, repo: str, name: str) -> bool:
    """Delete the half-uploaded asset *name* of *tag*, if any; True when one was deleted.

    An upload GitHub drops midway leaves an asset in state ``starter``: it downloads as a 404, the
    release object (and so ``--clobber``) does not list it, and every later upload of that name
    fails. Only the assets listing shows it. Same as hoopR-nba-stats-data's publisher.
    """

    def api(*args: str) -> str:
        return subprocess.run(
            ["gh", "api", *args], check=True, capture_output=True, text=True, timeout=120
        ).stdout

    try:
        rid = api(f"repos/{repo}/releases/tags/{tag}", "--jq", ".id").strip()
        listing = api(
            "--paginate",
            f"repos/{repo}/releases/{rid}/assets?per_page=100",
            "--jq",
            r'.[] | select(.state != "uploaded") | "\(.id)\t\(.name)"',
        )
        ids = [ln.split("\t")[0] for ln in listing.splitlines() if ln.split("\t")[1:] == [name]]
        for asset_id in ids:
            api("-X", "DELETE", f"repos/{repo}/releases/assets/{asset_id}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        print(f"WARNING: could not clear {name}: {exc.stderr or exc}", file=sys.stderr)
        return False
    return bool(ids)


def _gh(args: list[str]) -> None:
    """Run ``gh <args>``, a failed ``release upload`` up to three times.

    ``--clobber`` deletes the old asset first, so a failure in between leaves the file missing for
    users (wnba_player_impact_2021.csv, 2026-12-31). An upload is repeated after a 5xx, or once a
    half-uploaded copy is cleared; any other error, a spent request limit included, is final.
    """
    waits = _UPLOAD_RETRY_WAITS if args[:2] == ["release", "upload"] else ()
    for wait in (*waits, None):
        try:
            subprocess.run(
                ["gh", *args],
                check=True,
                stderr=subprocess.PIPE,
                text=True,
                timeout=1800 if waits else 300,
            )
            return
        except subprocess.TimeoutExpired as exc:
            print(f"gh {' '.join(args[:3])} timed out: {exc.stderr}", file=sys.stderr)
            raise
        except subprocess.CalledProcessError as exc:
            # the traceback leaves stderr out
            print(f"gh {' '.join(args[:3])}: {exc.stderr}", file=sys.stderr)
            if wait is None:
                raise
            repo = args[args.index("--repo") + 1]
            if _clear_unfinished(args[2], repo, Path(args[3]).name):
                continue
            if not re.search(r"HTTP 5\d\d", exc.stderr or ""):
                raise
            time.sleep(wait)


def _release_digests(tag: str, repo: str) -> dict[str, str] | None:
    """``{asset name: "sha256:<hex>"}`` for *tag* in ONE API call; ``None`` = no release.

    The release object embeds every asset with a GitHub-computed ``digest``, so
    one listing answers both "does the release exist" and "which assets
    changed" -- the droplet shares one 5,000/h quota. Only a 404 counts as
    absence; a rate limit / auth / network failure raises.
    """
    proc = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repo}/releases/tags/{tag}",
            "--jq",
            r'.assets[] | "\(.name)\t\(.digest)"',
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode:
        if "HTTP 404" in (proc.stderr or ""):
            return None
        raise RuntimeError(
            f"gh api releases/tags/{tag} --repo {repo} failed: {proc.stderr.strip()}"
        )
    return dict(ln.split("\t", 1) for ln in proc.stdout.splitlines() if "\t" in ln)


def _sha256(path: Path) -> str:
    with open(path, "rb") as fh:
        return "sha256:" + hashlib.file_digest(fh, "sha256").hexdigest()


def _gh_release_exists(tag: str, repo: str) -> bool:
    """True when ``tag`` exists on ``repo``.

    Asks REST, not ``gh release view``, which can say "release not found" of a release
    that exists when the request limit is spent. Only a 404 counts as absence -- a rate
    limit / auth / network failure must never be read as "release missing"
    (that misreading is what makes the caller run ``release create`` on a tag
    that already exists and crash the whole publish run).
    """
    proc = subprocess.run(
        ["gh", "api", f"repos/{repo}/releases/tags/{tag}", "--silent"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode == 0:
        return True
    stderr = (proc.stderr or "").strip()
    if "HTTP 404" in stderr:
        return False
    raise RuntimeError(f"could not check release {tag} on {repo}: {stderr}")


#: GitHub refuses a release asset of 2 GiB or more.
ASSET_LIMIT = 2 * 1024**3


def _csv_asset(csv: Path, tmp: Path) -> Path:
    """``csv``, or a ``.csv.gz`` of it in ``tmp`` when GitHub would refuse the plain file.

    The 2026 play-by-play is the first season over the limit (2.6 GB). The release then carries the
    ``.csv.gz`` in place of the ``.csv`` (owner's rule, 2026-12-12); no loader reads either.
    """
    if csv.stat().st_size < ASSET_LIMIT:
        return csv
    gz = tmp / f"{csv.name}.gz"
    # mtime=0: the same data gives the same bytes
    with (
        open(csv, "rb") as src,
        open(gz, "wb") as out,
        gzip.GzipFile(csv.name, "wb", 6, out, mtime=0) as dst,
    ):
        shutil.copyfileobj(src, dst, 1 << 20)
    log.warning(
        "%s is over GitHub's 2 GiB limit: %s goes up instead; a plain csv the release still has is old",
        csv.name,
        gz.name,
    )
    return gz


def _dataset_files(spec: DatasetSpec, season: int, base: Path, tmp: Path) -> list[Path]:
    """The season's assets; a csv the tree does not keep is written to ``tmp``."""
    root = build_io.dataset_dir(spec, base)
    pq = root / "parquet" / f"{spec.stem}_{season}.parquet"
    cands = [
        # .rds is wehoop::load_wbb_*'s ONLY read path -- publishing the parquet
        # without it silently freezes every downstream loader.
        root / "rds" / f"{spec.stem}_{season}.rds",
    ]
    files = [f for f in cands if f.exists()]
    csv = root / "csv" / f"{spec.stem}_{season}.csv"
    if spec.write_tree_csv:
        if csv.exists():
            files.append(_csv_asset(csv, tmp))
    elif pq.exists():
        # No tree csv: the crosswalks' crosswalk/*.csv IS the manifest, and the pbp's
        # are gigabytes nobody reads back. The release still carries a plain .csv (R's
        # file_types = c("rds", "csv", "parquet")), generated from the parquet. One left
        # in the tree by an older run is not looked at: it would be out of date.
        pl.read_parquet(pq).write_csv(tmp / csv.name)
        files.append(_csv_asset(tmp / csv.name, tmp))
    if spec.publish_manifest:
        # R's upload_wbb_manifest ships the manifest csv to the same release
        # tag; only the crosswalk scripts call it. Asset name == file name.
        manifest = build_io.manifest_path(spec, base)
        if manifest.exists():
            files.append(manifest)
    # Last: a rescore reads the published parquet, so it changes only once its rds and csv are up.
    return [*files, pq] if pq.exists() else files


def _built_files(spec: DatasetSpec, season: int, base: Path) -> list[Path]:
    """What ``io.write_dataset`` wrote for the season, whatever part of it is published."""
    return sorted(build_io.dataset_dir(spec, base).glob(f"*/{spec.stem}_{season}.*"))


def _stamp(tag: str, run: Callable[[list[str]], None], repo: str) -> None:
    """Re-stamp a tag's timestamp / package_function sidecars after an upload.

    R's sportsdataverse_save() attaches these to every published tag; the
    Python publisher dropped them, which left the tag carrying a timestamp.json
    frozen at the last R run while the data kept moving. Runs LAST so the stamp
    reflects the finished upload, and only when something actually uploaded --
    a stamp on a no-op run would claim data moved when it did not. Goes through
    the same injected ``run`` as the data assets so tests stay offline.
    """
    uploaded = upload_release_sidecars(
        tag, runner=run, pkg_function=PKG_FUNCTION.get(tag), repo=repo
    )
    log.info("stamped %s with %s", tag, ", ".join(uploaded))


def publish_dataset(
    spec: DatasetSpec,
    season: int,
    *,
    base: str | Path = "wbb",
    repo: str = DEFAULT_REPO,
    dry_run: bool = False,
    runner: Callable[[list[str]], None] | None = None,
    exists_check: Callable[[str, str], bool] | None = None,
    published: Callable[[str, str, str, Path], Path | None] | None = None,
) -> dict:
    """Upload a dataset/season's parquet + csv to the release, creating it if missing.

    Args:
        spec: Dataset spec (``dataset``/``stem``/``tag``) from ``config.REGISTRY``.
        season: Season year; must match the files already written by ``io.write_dataset``.
        base: Root directory containing ``{dataset}/{parquet,csv}/...``.
        repo: ``owner/repo`` slug for the release target.
        dry_run: If True, skip all ``gh`` calls and print the would-be uploads.
        runner: Injectable ``gh`` arg-list executor; defaults to a real subprocess call.
        exists_check: Injectable ``(tag, repo) -> bool`` release-existence check.
        published: Injectable fetch of the published parquet for ``publish_guard.check``; with an
            injected ``runner`` or ``exists_check`` the check runs only when this is given too.

    Returns:
        dict: ``{"tag": ..., "files": [...], "uploaded": <count>}``.

    Raises:
        publish_guard.PublishGuardError: The parquet lost rows, games, players, columns or ids the
            published one has. Nothing is uploaded.

    Example:
        Quick start::

            from wbb_data_build.config import REGISTRY
            from wbb_data_build import publish
            publish.publish_dataset(REGISTRY["team_box"], 2025)
    """
    if spec.dataset == "pbp":
        # Before anything else (before the on-the-fly csv is even generated):
        # the pbp asset ships WP-enriched or not at all. Applies to dry runs
        # too -- a dry run that would be refused for real says so.
        pq = build_io.dataset_dir(spec, Path(base)) / "parquet" / f"{spec.stem}_{season}.parquet"
        if not pq.exists():
            raise UnenrichedPbpError(
                f"{pq.name}: no pbp parquet under {base}; refusing to publish a pbp "
                "release asset from leftover files"
            )
        rates = assert_wp_enriched(pq)
        log.info("%s %s: WP contract ok -- finite rates %s", spec.dataset, season, rates)
    with tempfile.TemporaryDirectory(prefix="wbb_publish_") as tmp:
        return _publish(
            spec, season, Path(base), Path(tmp), repo, dry_run, runner, exists_check, published
        )


def _publish(
    spec: DatasetSpec,
    season: int,
    base: Path,
    tmp: Path,
    repo: str,
    dry_run: bool,
    runner: Callable[[list[str]], None] | None,
    exists_check: Callable[[str, str], bool] | None,
    published: Callable[[str, str, str, Path], Path | None] | None,
) -> dict:
    """:func:`publish_dataset` once the pbp contract holds; ``tmp`` is deleted when it returns."""
    run = runner or _gh
    exists = exists_check or _gh_release_exists
    files = _dataset_files(spec, season, base, tmp)
    if not files:
        log.warning("%s %s: no files to publish under %s", spec.dataset, season, base)
    verify = spec.dataset.endswith("_crosswalk") and not dry_run and exists_check is None
    assets = [p for p in files if p.stem == f"{spec.stem}_{season}"]
    if verify and {p.suffix for p in assets} != {".csv", ".parquet", ".rds"}:
        raise RuntimeError(f"incomplete {spec.dataset} for {season}")
    remote = _release_digests(spec.tag, repo) if verify else None
    if verify:
        files.sort(key=lambda f: f.suffix == ".parquet")
        if (
            remote
            and all(f.name in remote for f in files)
            and all(
                (remote.get(p.name) or "").startswith("sha256:")
                if p.suffix == ".rds"
                else remote.get(p.name) == _sha256(p)
                for p in assets
            )
        ):
            return {"tag": spec.tag, "files": [str(f) for f in files], "uploaded": 0}
    if not dry_run and (remote is None if verify else not exists(spec.tag, repo)):
        log.info("release %s missing on %s -- creating it", spec.tag, repo)
        try:
            run(
                [
                    "release",
                    "create",
                    spec.tag,
                    "--repo",
                    repo,
                    "--title",
                    spec.tag,
                    "--notes",
                    f"{spec.tag} (WBB dataset, Python-built).",
                ]
            )
        except subprocess.CalledProcessError as exc:
            # Belt-and-suspenders for the race exists() didn't catch (e.g. a
            # concurrent run created the tag between the check and here).
            stderr = (exc.stderr or "").lower() if isinstance(exc.stderr, str) else ""
            if "already exists" in stderr:
                log.info("release %s already exists on %s -- continuing", spec.tag, repo)
            else:
                raise
    pq_asset = next((f for f in files if f.suffix == ".parquet"), None)
    real = runner is None and exists_check is None
    if not dry_run and pq_asset is not None and (real or published is not None):
        # Every asset derives from the parquet, so a parquet that lost data stops them all.
        publish_guard.check(
            spec.dataset,
            season,
            pq_asset,
            tag=spec.tag,
            repo=repo,
            base=base,
            league="wbb",
            fetch=published,
            files=_built_files(spec, season, base),
            manifest=build_io.manifest_path(spec, base),
        )
    count = 0
    for f in files:
        size = human_size(f.stat().st_size)
        if dry_run:
            log.info("[dry-run] upload %s (%s) -> %s:%s", f, size, repo, spec.tag)
            continue
        log.info("uploading %s (%s) -> %s:%s", f.name, size, repo, spec.tag)
        run(["release", "upload", spec.tag, str(f), "--repo", repo, "--clobber"])
        count += 1
        log.info("uploaded %s -> %s (asset %d/%d)", f.name, spec.tag, count, len(files))
    if verify:
        confirmed = _release_digests(spec.tag, repo) or {}
        failed = [p.name for p in assets if confirmed.get(p.name) != _sha256(p)]
        if failed:
            raise RuntimeError(f"unverified release assets {failed}, retry season {season}")
    if count:
        _stamp(spec.tag, run, repo)
    return {"tag": spec.tag, "files": [str(f) for f in files], "uploaded": count}
