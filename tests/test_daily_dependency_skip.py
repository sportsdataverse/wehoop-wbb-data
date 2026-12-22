"""The daily processor skips a dataset whose tree input failed to rebuild in the same run.

A failed build leaves the previous run's parquet in place. team_box / player_box read the
season pbp for their second-chance columns, shots read the pbp, the schedule flags read the
pbp/box game ids, and player_core / player_season_stats read player_box: built anyway, they
would publish stale input as fresh. A dataset that built nothing (rc 4, no final game listed
yet) is not a failure, but its tree file is the previous run's, so shots and wp_enrich, which
read the pbp, skip it. This runs the processor's own ``run_py`` and wp_enrich step (cut out of
the script) under bash with ``uv`` stubbed.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SH = Path(__file__).resolve().parents[1] / "scripts" / "daily_wbb_data_processor.sh"
ORDER = ["pbp", "team_box", "player_box", "player_core", "schedules", "shots", "rosters",
         "player_season_stats", "team_season_stats", "standings", "game_rosters", "officials"]  # fmt: skip
BASH = shutil.which("bash")


def _cut(text: str, start: str) -> str:
    """The block from the line starting ``start`` to its closing line at the same indent."""
    lines = text.splitlines()
    i = next(n for n, line in enumerate(lines) if line.strip().startswith(start))
    indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
    close = indent + ("fi" if start.endswith("then") else {"(": ")", "{": "}"}[start[-1]])
    j = next(n for n in range(i + 1, len(lines)) if lines[n] == close)
    return "\n".join(line[len(indent) :] for line in lines[i : j + 1])


def _run(tmp_path: Path, fail: str, rc: int = 1, wp: bool = False, i: int = 2027) -> dict[str, str]:
    sh = SH.read_text(encoding="utf-8")
    script = "\n".join([
        "set -u",
        _cut(sh, "declare -A BUILD_DEPENDS_ON=("),
        _cut(sh, "declare -A BUILD_FIRST_SEASON=("),
        f"i={i}; " "RAW_ROOT=raw; SEASON_RC=0; WP_INPUT_RC=0; declare -A DS_FAILED=(); declare -A DS_EMPTY=()",
        # uv run python -m <pkg> --dataset <ds> ...: record the build, exit $RC for the chosen one;
        # uv run python -m <lg>_model_03_wp_enrich ...: record "wp_enrich"
        'uv() { if [ "$5" != "--dataset" ]; then echo wp_enrich >> "$BUILT"; return 0; fi; '
        'echo "$*" >> "$ARGS"; echo "$6" >> "$BUILT"; [ "$6" = "$FAIL" ] && return "$RC"; return 0; }',
        _cut(sh, "run_py() {"),
        f"for ds in {' '.join(ORDER)}; do run_py \"$ds\"; done",
        _cut(sh, 'if [ "${WP_INPUT_RC:-0}" != "0" ]; then') if wp else ":",
        'echo "SEASON_RC=$SEASON_RC"; echo "WP_INPUT_RC=$WP_INPUT_RC"; echo "FAILED=${!DS_FAILED[*]}"; '
        'echo "EMPTY=${!DS_EMPTY[*]}"',
    ])  # fmt: skip
    (tmp_path / "python").mkdir()
    (tmp_path / "built.txt").write_text("")
    (tmp_path / "args.txt").write_text("")
    proc = subprocess.run(
        [BASH, "-c", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={
            "FAIL": fail,
            "RC": str(rc),
            "BUILT": str(tmp_path / "built.txt"),
            "ARGS": str(tmp_path / "args.txt"),
            "PATH": "",
        },
    )
    assert proc.returncode == 0, proc.stderr
    out = dict(re.findall(r"^(\w+)=(.*)$", proc.stdout, flags=re.M))
    out["built"] = (tmp_path / "built.txt").read_text().split()
    out["args"] = (tmp_path / "args.txt").read_text().splitlines()
    out["stdout"] = proc.stdout
    return out


pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


def test_nothing_fails_everything_builds(tmp_path):
    r = _run(tmp_path, "")
    assert r["built"] == ORDER
    assert r["SEASON_RC"] == "0" and r["WP_INPUT_RC"] == "0" and r["FAILED"] == ""


def test_a_failed_pbp_skips_every_dataset_that_reads_it(tmp_path):
    r = _run(tmp_path, "pbp")
    skipped = {"team_box", "player_box", "player_core", "schedules", "shots", "player_season_stats"}
    assert r["built"] == [d for d in ORDER if d not in skipped]
    assert set(r["FAILED"].split()) == skipped | {"pbp"}
    assert r["SEASON_RC"] != "0" and r["WP_INPUT_RC"] != "0"
    assert "team_box for season 2027 skipped: pbp failed this run" in r["stdout"]


def test_a_failed_player_box_skips_only_its_readers(tmp_path):
    r = _run(tmp_path, "player_box")
    skipped = {"player_core", "schedules", "player_season_stats"}
    assert r["built"] == [d for d in ORDER if d not in skipped]
    assert set(r["FAILED"].split()) == skipped | {"player_box"}
    # schedules is a wp_enrich input: skipping it must hold wp_enrich back too
    assert r["WP_INPUT_RC"] != "0"


def test_nothing_failing_runs_wp_enrich(tmp_path):
    r = _run(tmp_path, "", wp=True)
    assert r["built"] == [*ORDER, "wp_enrich"]


def test_the_daily_processor_passes_allow_empty_and_publishes_all_but_pbp(tmp_path):
    r = _run(tmp_path, "")
    assert r["args"] and all("--allow-empty" in a.split() for a in r["args"])
    pbp = next(a for a in r["args"] if a.split()[5] == "pbp")
    assert "--publish" not in pbp.split()  # pbp's only writer is the WP stage
    assert all("--publish" in a.split() for a in r["args"] if a.split()[5] != "pbp")


def test_a_pbp_that_built_nothing_skips_its_readers_and_wp_enrich_without_failing(tmp_path):
    r = _run(tmp_path, "pbp", rc=4, wp=True)
    # everything that reads the tree pbp would publish the previous run's file as fresh; schedules is
    # exempt (it builds from the raw schedule and must keep refreshing before the first game is final)
    skipped = {"team_box", "player_box", "player_core", "shots", "player_season_stats"}
    assert r["built"] == [d for d in ORDER if d not in skipped]
    assert set(r["EMPTY"].split()) == skipped | {"pbp"}
    assert r["SEASON_RC"] == "0" and r["WP_INPUT_RC"] == "0" and r["FAILED"] == ""
    assert "skipping wp_enrich" in r["stdout"] and "wp_enrich" not in r["built"]


@pytest.mark.parametrize("empty", ["schedules", "team_box", "player_box"])
def test_an_empty_wp_input_or_box_holds_wp_enrich_and_its_readers_back(tmp_path, empty):
    r = _run(tmp_path, empty, rc=4, wp=True)
    assert empty in r["EMPTY"].split()
    if empty != "player_box":  # player_box is not a wp_enrich input
        assert "wp_enrich" not in r["built"] and "skipping wp_enrich" in r["stdout"]
    if empty == "player_box":
        assert "player_core" not in r["built"] and "player_season_stats" not in r["built"]
    assert r["SEASON_RC"] == "0" and r["FAILED"] == ""


def test_a_failed_pbp_still_fails_and_holds_wp_enrich_back(tmp_path):
    r = _run(tmp_path, "pbp", wp=True)
    assert "wp_enrich" not in r["built"]
    assert r["SEASON_RC"] != "0"


def test_a_season_before_the_play_by_play_still_publishes_its_schedule(tmp_path):
    """ESPN has no women's play-by-play or box score before 2004: that is not a failed build."""
    r = _run(tmp_path, "", wp=True, i=2003)
    assert set(r["built"]) == {"schedules", "standings"}
    assert set(r["EMPTY"].split()) == set(ORDER) - {"schedules", "standings"}
    assert r["SEASON_RC"] == "0" and r["WP_INPUT_RC"] == "0" and r["FAILED"] == ""
    schedules = next(a for a in r["args"] if a.split()[5] == "schedules")
    assert "--publish" in schedules.split()
    assert "pbp starts in 2004; season 2003 skipped" in r["stdout"]
    assert "skipping wp_enrich" in r["stdout"]


def test_a_dataset_builds_from_its_first_season(tmp_path):
    late = {2004: {"player_season_stats", "team_season_stats", "officials", "rosters"}}
    late |= {2010: {"officials", "rosters"}, 2014: {"rosters"}, 2026: set()}
    for season, skipped in late.items():
        (tmp_path / str(season)).mkdir()
        built = _run(tmp_path / str(season), "", wp=True, i=season)["built"]
        assert built == [*(d for d in ORDER if d not in skipped), "wp_enrich"], season


def test_a_failure_before_the_first_season_still_fails(tmp_path):
    r = _run(tmp_path, "schedules", wp=True, i=2003)
    assert r["SEASON_RC"] != "0" and r["FAILED"] == "schedules"


DERIVED = ["rolling_windows", "metric_curves", "percentiles"]


def _run_derived(
    tmp_path: Path,
    *,
    state: str = "",
    mode: str = "python",
    rc: int = 0,
    i: int = 2027,
    stale: str = "",
):
    """The processor's own ``run_py_derived`` over the three derived datasets; ``uv`` exits ``rc``."""
    sh = SH.read_text(encoding="utf-8")
    script = "\n".join([
        "set -u",
        _cut(sh, "declare -A DERIVED_DEPENDS_ON=("),
        _cut(sh, "declare -A DERIVED_FIRST_SEASON=("),
        re.search(r'^PY_DERIVED=".*"$', sh, flags=re.M).group(0),
        f"i={i}; LANG_MODE={mode}; SEASON_RC=0; declare -A DS_FAILED=(); declare -A DS_EMPTY=(); {state}",
        f"STALE_HISTORY={stale or tmp_path / 'stale_unused'}",
        f'uv() {{ echo "$*" >> "$ARGS"; return {rc}; }}',
        _cut(sh, "run_py_derived() {"),
        'for ds in $PY_DERIVED; do run_py_derived "$ds"; done',
        'echo "SEASON_RC=$SEASON_RC"',
    ])  # fmt: skip
    args = tmp_path / "args.txt"
    args.write_text("")
    proc = subprocess.run(
        [BASH, "-c", script], capture_output=True, text=True, env={"ARGS": str(args), "PATH": ""}
    )
    assert proc.returncode == 0, proc.stderr
    calls = [a.split() for a in args.read_text().splitlines()]
    return [c[c.index("--dataset") + 1] for c in calls], calls, proc.stdout


def test_derived_datasets_build_and_publish(tmp_path):
    built, calls, out = _run_derived(tmp_path)
    assert built == DERIVED and "SEASON_RC=0" in out
    assert all({"--publish", "--allow-empty"} <= set(c) for c in calls)


@pytest.mark.parametrize(
    "state,left",
    [
        ("DS_FAILED[shots]=1", ["metric_curves", "percentiles"]),
        ("DS_EMPTY[team_box]=1", ["rolling_windows", "metric_curves"]),
        ("DS_FAILED[schedules]=1", ["metric_curves"]),
    ],
)
def test_a_derived_dataset_waits_for_the_tree_files_it_reads(tmp_path, state, left):
    built, _, out = _run_derived(tmp_path, state=state)
    assert built == left
    assert "was not rebuilt this run" in out


def test_an_unbuilt_earlier_season_stops_the_later_rolling_windows(tmp_path):
    """2027's windows read 2026's shots: a range run that failed there must not publish 2027."""
    stale = str(tmp_path / "stale")
    first = _run_derived(tmp_path, state="DS_FAILED[shots]=1", i=2026, stale=stale)
    assert "rolling_windows" not in first[0]
    built, _, out = _run_derived(tmp_path, i=2027, stale=stale)
    assert built == ["metric_curves", "percentiles"]
    assert "earlier season's shots or schedules" in out


@pytest.mark.parametrize(
    "mode,rc,marked", [("python", 1, True), ("python", 0, False), ("derived", 1, False)]
)
def test_a_rejected_push_stops_the_later_rolling_windows(tmp_path, mode, rc, marked):
    """The rejected commit is dropped with its rebuilt shots, so 2027 would read the old 2026."""
    stale = tmp_path / "stale"
    sh = SH.read_text(encoding="utf-8")
    (push,) = [
        ln for ln in sh.splitlines() if ln.strip().startswith('sdv_commit_push "WBB Data update')
    ]
    mark = _cut(sh, 'if [ -s "/tmp/_push_rc_$i" ] && [ "$LANG_MODE" != "derived" ]; then')
    script = "\n".join([
        f"set -u; i=2026; LANG_MODE={mode}; STALE_HISTORY={stale}",
        f"sdv_commit_push() {{ return {rc}; }}",
        f"{push}\n{mark}".replace("/tmp/_push_rc_", f"{tmp_path}/push_rc_"),
    ])  # fmt: skip
    subprocess.run([BASH, "-c", script], check=True, env={"PATH": ""})
    assert (tmp_path / "push_rc_2026").exists() == (rc != 0)
    built = _run_derived(tmp_path, i=2027, stale=str(stale))[0]
    assert ("rolling_windows" not in built) == marked


def test_only_a_backfill_skips_the_missing_season_check(tmp_path):
    assert all("--allow-gaps" not in c for c in _run_derived(tmp_path)[1])
    assert all("--allow-gaps" in c for c in _run_derived(tmp_path, mode="derived")[1])


def test_the_derived_datasets_run_after_the_core_ones_are_published():
    sh = SH.read_text(encoding="utf-8")
    call = sh.index('run_py_derived "$ds"')
    assert sh.index("_model_03_wp_enrich -s") < call < sh.index("sdv_commit_push", call)


def test_a_derived_failure_fails_a_backfill_but_not_the_daily_run(tmp_path):
    assert "SEASON_RC=0" in _run_derived(tmp_path, rc=1)[2]
    assert "SEASON_RC=1" in _run_derived(tmp_path, rc=1, mode="derived")[2]
    # rc 4 is "nothing to build yet", never a failure
    assert "SEASON_RC=0" in _run_derived(tmp_path, rc=4, mode="derived")[2]


def test_the_curves_have_no_season_before_2019(tmp_path):
    assert _run_derived(tmp_path, i=2018, mode="derived")[0] == ["rolling_windows", "percentiles"]
    assert _run_derived(tmp_path, i=2019, mode="derived")[0] == DERIVED


def test_the_scripts_first_seasons_are_the_builders():
    from wbb_data_build.config import FIRST_SEASON

    sh = SH.read_text(encoding="utf-8")
    seasons = {
        name: {
            k: int(v)
            for k, v in re.findall(
                r"\[(\w+)\]=(\d+)", _cut(sh, f"declare -A {name}_FIRST_SEASON=(")
            )
        }
        for name in ("BUILD", "DERIVED")
    }
    assert seasons["DERIVED"] == {d: FIRST_SEASON[d] for d in DERIVED}
    assert seasons["BUILD"] == {d: y for d, y in FIRST_SEASON.items() if d not in DERIVED}


def test_derived_datasets_are_off_in_the_daily_run_until_switched_on():
    sh = SH.read_text(encoding="utf-8")
    gate = 'if [ "${SDV_PUBLISH_DERIVED:-}" = "1" ] && [ "$LANG_MODE" != "R" ]; then'
    assert sh.count('run_py_derived "$ds"') == 1
    assert sh.index(gate) < sh.index('run_py_derived "$ds"')
    assert "SDV_PUBLISH_DERIVED=1;;" in sh  # `-l derived` asks for them by name
    yml = (SH.parents[1] / ".github/workflows/daily_wbb.yml").read_text(encoding="utf-8")
    assert "SDV_PUBLISH_DERIVED: ${{ (vars.SDV_PUBLISH_DERIVED || '1') != '0' && '1' || '0' }}" in yml and "-l derived" in yml
