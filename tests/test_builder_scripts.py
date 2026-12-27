"""The numbered builder entrypoints, one per Python-built dataset.

Numbers are build order, not registry order: shots project the built pbp
parquet, and schedules stamp flags from the built pbp/team_box/player_box
parquets, so those have to exist first.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import polars as pl
import pytest
from wbb_data_build.config import REGISTRY

PY_DIR = Path(__file__).resolve().parents[1] / "python"

# dataset -> its number. Dependency order, which is what the daily processor runs.
NUMBERED = {
    "pbp": 1,
    "team_box": 2,
    "player_box": 3,
    "player_core": 4,
    "schedules": 5,
    "shots": 6,
    "rosters": 7,
    "player_season_stats": 8,
    "team_season_stats": 9,
    "standings": 10,
    "game_rosters": 11,
    "officials": 12,
    "team_crosswalk": 13,
    "schedule_crosswalk": 14,
    "player_crosswalk": 15,
    "rolling_windows": 16,
    "metric_curves": 17,
    "percentiles": 18,
}

# Nothing is R-only any more; R/wbb_1{3,4,5}_*.R remain as the `-l R` rollback.
R_ONLY: dict[str, int] = {}


def _path(dataset: str) -> Path:
    return PY_DIR / f"espn_wbb_{NUMBERED[dataset]:02d}_{dataset}_creation.py"


def test_every_python_built_dataset_has_a_script():
    missing = [d for d in sorted(NUMBERED) if not _path(d).exists()]
    assert missing == []


def test_the_numbering_covers_the_registry_exactly():
    """A registry entry with no script and no R owner is a dataset nobody can
    run directly."""
    assert set(NUMBERED) | set(R_ONLY) == set(REGISTRY)


def test_numbers_are_unique_and_contiguous():
    assert sorted(NUMBERED.values()) == list(range(1, len(NUMBERED) + 1))


def test_the_all_builder_exists():
    assert (PY_DIR / "espn_wbb_00_all_creation.py").exists()


@pytest.mark.parametrize("dataset", sorted(NUMBERED), ids=sorted(NUMBERED))
def test_script_declares_its_dataset(dataset):
    path = _path(dataset)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(path.stem, None)
    assert module.DATASET == dataset


@pytest.mark.parametrize("dataset", sorted(NUMBERED), ids=sorted(NUMBERED))
def test_script_help_exits_zero(dataset):
    proc = subprocess.run(
        [sys.executable, str(_path(dataset)), "--help"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "--start" in proc.stdout


def test_all_builder_runs_datasets_in_dependency_order():
    """pbp before shots (shots read the built pbp parquet) and before schedules
    (schedules stamp flags from the built parquets)."""
    path = PY_DIR / "espn_wbb_00_all_creation.py"
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(path.stem, None)
    order = list(module.ORDER)
    assert set(order) == set(NUMBERED)
    assert order.index("pbp") < order.index("shots")
    assert order.index("pbp") < order.index("schedules")
    assert order.index("team_box") < order.index("schedules")
    assert order.index("player_box") < order.index("schedules")
    for derived in ("rolling_windows", "metric_curves", "percentiles"):
        assert order.index(derived) > max(
            order.index(d) for d in ("shots", "schedules", "team_box")
        )


def _run_all(monkeypatch, argv, broken=()):
    """The all-datasets builder with ``build_season`` recorded; ``broken`` (dataset, season) raise."""
    path = PY_DIR / "espn_wbb_00_all_creation.py"
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    built = []

    def _build(dataset, season, **_):
        if (dataset, season) in broken:
            raise RuntimeError("no")
        built.append((dataset, season))
        return pl.DataFrame({"x": [1]})

    monkeypatch.setattr(module, "build_season", _build)
    return module.main(argv), built


def test_all_builder_skips_a_derived_dataset_before_its_first_season(monkeypatch):
    rc, built = _run_all(monkeypatch, ["-s", "2018"])
    assert rc == 0
    assert ("metric_curves", 2018) not in built and ("rolling_windows", 2018) in built


def test_all_builder_skips_every_dataset_before_its_first_season(monkeypatch):
    rc, built = _run_all(monkeypatch, ["-s", "2002"])
    assert rc == 0
    assert ("schedules", 2002) in built
    assert not {("pbp", 2002), ("team_box", 2002), ("officials", 2002)} & set(built)


@pytest.mark.parametrize(
    "broken,skipped",
    [
        ("team_box", {("percentiles", 2025)}),
        ("shots", {("rolling_windows", 2025), ("rolling_windows", 2026)}),
        (
            "schedules",
            {("rolling_windows", 2025), ("rolling_windows", 2026), ("percentiles", 2025)},
        ),
    ],
)
def test_all_builder_skips_a_derived_dataset_whose_input_failed(monkeypatch, broken, skipped):
    """The failed dataset's previous file is still in the tree; nothing is published from it."""
    rc, built = _run_all(monkeypatch, ["-s", "2025", "-e", "2026"], {(broken, 2025)})
    assert rc == 1
    every = {(d, y) for d in NUMBERED for y in (2025, 2026)}
    # rosters start in 2026, so 2025 is skipped whatever fails
    assert every - set(built) == skipped | {(broken, 2025), ("rosters", 2025)}


DAILY_SH = Path(__file__).resolve().parents[1] / "scripts" / "daily_wbb_data_processor.sh"


def test_wp_enrich_is_gated_on_every_input_it_reads():
    """wp_enrich reads pbp + schedules + team_box out of the tree.

    A failed auxiliary build leaves the PREVIOUS run's parquet in place, so
    gating only on pbp let enrichment run on stale schedules/team_box and
    publish them as fresh. The guard has to cover all three.
    """
    sh = DAILY_SH.read_text(encoding="utf-8")
    assert "PBP_RC" not in sh, "the pbp-only guard is back; wp_enrich needs all three inputs"
    for ds in ("pbp", "schedules", "team_box"):
        assert ds in sh
    # GAP_RC (3) = built + published, only the release check failed: inputs stay fresh
    assert 'if [ "$rc" -ne 3 ]; then WP_INPUT_RC=$rc; fi;;' in sh
    arm = r"\*_01_pbp\*\|\*_02_team_box\*\|\*_03_player_box\*\)((?!;;).)*?WP_INPUT_RC=\$rc"
    assert re.search(arm, sh, flags=re.S)
    assert 'if [ "${WP_INPUT_RC:-0}" != "0" ]; then' in sh
