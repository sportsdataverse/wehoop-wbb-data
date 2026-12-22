# Derived-dataset fixtures

Real released files, laid out as this repo's tree, for `tests/wbb_data_build/test_derived_datasets.py`.
All downloaded 2026-12-22 from `sportsdataverse/sportsdataverse-data`.

| Files | Release | Rows | Selection |
|---|---|---|---|
| `shots/parquet/shots_{2015,2016}` | `espn_womens_college_basketball_shots` | 4,306 / 4,962 | every shot of Minnesota's (ESPN team 135) games; the columns `COLLEGE_SHOT_COLUMNS` |
| `schedules/parquet/wbb_schedule_{2015,2016}` | `espn_womens_college_basketball_schedules` | 33 / 32 | Minnesota's games |
| `team_box/parquet/team_box_2007`, `schedules/parquet/wbb_schedule_2007` | `..._team_boxscores`, `..._schedules` | 928 / 5,239 | the whole 2006-07 season, the columns `basketball_team_games()` reads (a copy of sportsdataverse-py `tests/fixtures/basketball_percentiles/wbb_2007_*`) |
| `ncaa_wbb_shots_2026_slice` | `ncaa_wbb_shots` | 353 | three contests (a copy of sportsdataverse-py `tests/fixtures/metric_curves/`) |

Checks made when the slices were cut:

- Minnesota's 40 `rolling_windows` rows for 2016 are the same from the slice as from the two full seasons
  (`delta_prev_rank`, which ranks the whole league, aside).
- ESPN logged games 400596617, 400609024 and 400609094 twice in part, so 2014-15 exercises the repeat rule.
- ESPN's box scores of the shot-chart contests: George Washington (45) 32-61, Idaho (70) 29-81. Both match.
