"""Typed schema declarations for the released datasets.

The models declare the schema, not the rows: they are asserted frame-level
against a built frame, never row-by-row (pydantic over a multi-million-row pbp
frame is a performance trap).
"""

from __future__ import annotations

import glob
from pathlib import Path

import polars as pl
import pytest
from wbb_data_build.config import REGISTRY
from wbb_data_build.ids import is_id_column
from wbb_data_build.models import (
    MODELS,
    TEXT_IDS,
    WIDE_IDS,
    add_declared_columns,
    check_frame,
    polars_schema,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

# Datasets with no Python model. All three crosswalks are Python-built but
# deliberately model-less: their id columns are the PUBLISHED contract
# (espn_team_id Int32; fox_team_id / espn_game_id / espn_athlete_id String), so
# declaring one would either lie about the dtypes or force the Int64 invariant
# below onto assets that never had it.
NO_MODEL = {"team_crosswalk", "schedule_crosswalk", "player_crosswalk"}


def test_every_modelled_dataset_is_in_the_registry():
    assert set(MODELS) == set(REGISTRY) - NO_MODEL


@pytest.mark.parametrize("dataset", sorted(MODELS), ids=sorted(MODELS))
def test_polars_schema_is_derivable(dataset):
    assert len(polars_schema(dataset)) > 0


@pytest.mark.parametrize("dataset", sorted(MODELS), ids=sorted(MODELS))
def test_every_id_column_is_declared_int32(dataset):
    """Ids are join keys. The released assets shipped the same id as Int32,
    Int64 and String across datasets, which made them unjoinable.

    Int32 is the width those assets carry and the width the R chain writes.
    The only exemptions are WIDE_IDS (ids that do not FIT Int32) and TEXT_IDS
    (the derived datasets' cross-league text ids), and both are asserted
    separately below rather than merely skipped here.
    """
    schema = polars_schema(dataset)
    wrong = {
        c: str(t)
        for c, t in schema.items()
        if is_id_column(c) and t != pl.Int32 and (dataset, c) not in WIDE_IDS | TEXT_IDS
    }
    assert wrong == {}, f"{dataset}: id columns not declared Int32: {wrong}"


def test_wide_ids_are_declared_int64_and_actually_need_it():
    """A WIDE_IDS entry is a claim that the column overflows Int32.

    Pinning it keeps the exemption honest: without this, the set is a place to
    silence a narrowing complaint rather than a record of a measured fact. The
    ESPN pbp play id is the game id with a sequence appended -- 18 digits
    (401804836115156657 in tests/fixtures) against an Int32 ceiling of
    2,147,483,647 -- so it genuinely cannot narrow. `schedules.id` is the
    counterexample that makes the (dataset, column) key necessary rather than a
    bare column name: it maxes at 401,865,139 and narrows fine.
    """
    assert WIDE_IDS, "the exemption set should be explicit, even if it shrinks to empty"
    for dataset, column in WIDE_IDS:
        assert polars_schema(dataset)[column] == pl.Int64, (dataset, column)
    assert ("schedules", "id") not in WIDE_IDS
    assert polars_schema("schedules")["id"] == pl.Int32


def test_text_ids_are_declared_text_and_never_canonicalized():
    assert TEXT_IDS
    for dataset, column in TEXT_IDS:
        assert polars_schema(dataset)[column] == pl.Utf8, (dataset, column)
        assert REGISTRY[dataset].canonicalize is False
        assert "id_source" in polars_schema(dataset)


def test_model_rejects_type_coercion():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        MODELS["pbp"](game_id="401811123")  # str where an Int64 id is declared


def test_check_frame_accepts_a_matching_frame():
    schema = polars_schema("officials")
    frame = pl.DataFrame(schema=schema)
    assert check_frame("officials", frame) == []


def test_check_frame_reports_a_missing_column():
    frame = pl.DataFrame({"game_id": [1]}, schema={"game_id": pl.Int64})
    problems = check_frame("officials", frame)
    assert any("missing column" in p for p in problems)


def test_check_frame_tolerates_widening_but_not_narrowing():
    """An Int32 id read back from an older asset is losslessly an Int64; a
    String one is not."""
    ok = pl.DataFrame(schema={**polars_schema("officials"), "game_id": pl.Int32})
    assert [p for p in check_frame("officials", ok) if "game_id" in p] == []
    bad = pl.DataFrame(schema={**polars_schema("officials"), "game_id": pl.Utf8})
    assert any("game_id" in p for p in check_frame("officials", bad))


def test_add_declared_columns_fills_what_the_payload_lacked():
    """A preseason schedule has no finished game, so ESPN sends no winner or
    alt-detail fields; the written frame must still carry every declared column
    (typed null), and a column the frame already has is left untouched."""
    frame = pl.DataFrame({"game_id": [1, 2], "home_score": ["70", "61"]})
    out = add_declared_columns("schedules", frame)
    assert [p for p in check_frame("schedules", out) if "missing column" in p] == []
    declared = polars_schema("schedules")
    assert out.schema["home_winner"] == declared["home_winner"]
    assert out["home_winner"].null_count() == 2
    assert out.schema["home_score"] == pl.Utf8  # existing column not cast
    assert out.columns[:2] == ["game_id", "home_score"]  # existing order kept


def test_add_declared_columns_passes_undeclared_datasets_through():
    frame = pl.DataFrame({"x": [1]})
    assert add_declared_columns("team_crosswalk", frame).equals(frame)


@pytest.mark.archive
@pytest.mark.parametrize("dataset", sorted(MODELS), ids=sorted(MODELS))
def test_model_matches_the_built_parquet(dataset):
    """The declared schema must describe what the pipeline actually writes."""
    spec = REGISTRY[dataset]
    built = sorted(
        glob.glob(str(REPO_ROOT / "wbb" / dataset / "parquet" / f"{spec.stem}_*.parquet"))
    )
    if not built:
        pytest.skip(f"no built parquet for {dataset}")
    frame = pl.read_parquet(built[-1], n_rows=1)
    problems = [p for p in check_frame(dataset, frame) if "missing column" in p]
    assert problems == [], "\n".join(problems)
