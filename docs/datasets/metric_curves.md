# `metric_curves`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_17_metric_curves_creation.py`](../../python/espn_wbb_17_metric_curves_creation.py) |
| **Release tag** | [`ncaa_wbb_metric_curves`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/ncaa_wbb_metric_curves) |
| **File stem** | `metric_curves_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2019–2027 (9 seasons) |
| **Last published** | 2026-12-28 (newest release asset) |
| **Tag created** | 2026-12-22 |
| **Release assets** | 31 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_ncaa_wbb_metric_curves()` |
| **Python** | `sportsdataverse.wbb.load_ncaa_wbb_metric_curves()` |

These loaders are in the GitHub versions of wehoop and sportsdataverse; they reach CRAN and PyPI with the next releases.

## Join keys

| column | joins to |
|---|---|
| `entity_id` | ESPN team id as text on a team row. On a player row, the stats.ncaa.org player id: it is new every season, and `player_crosswalk.ncaa_player_id` maps it to ESPN. |
| `team_id` | ESPN team id as text; cast it to an integer to join `team_id`. |

## Automation

`.github/workflows/daily_wbb.yml` — the daily `-l python` run builds and publishes this dataset, unless the repository variable `SDV_PUBLISH_DERIVED` is `0`. `bash scripts/daily_wbb_data_processor.sh -s 2004 -e 2026 -l derived` (the workflow's `derived_only` input) builds and publishes past seasons. There is no R version.

## Columns

| col_name | type | description |
|---|---|---|
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `entity_type` | String | Which aggregate the row is: "league", "team" or "player" on metric_curves; always "player" on rolling_windows. |
| `entity_id` | String | ESPN team id on a team row, the stats.ncaa.org player id on a player row (a new one every season), both as text; null on the league row. |
| `entity_name` | String | NCAA team name on a team row, the shooter's name on a player row, null on the league row. |
| `team_id` | String | ESPN team id of the player's team, as text; null on league and team rows (a team row's id is `entity_id`). |
| `id_source` | String | Whose player ids `entity_id` holds -- "espn" on rolling_windows, "ncaa" (stats.ncaa.org) on metric_curves. |
| `metric` | String | What the row measures: "fg_pct" or "fg3_pct" on rolling_windows, "fg_pct_by_shot_distance" on metric_curves. |
| `down` | Int64 | Null on every row; only the football curves of the shared contract use it. |
| `x_lo` | Float64 | Lower edge of the shot-distance bucket in feet, inclusive. |
| `x_hi` | Float64 | Upper edge of the shot-distance bucket in feet, exclusive. |
| `attempts` | Int64 | Field-goal attempts in the bucket. An empty bucket has no row. |
| `successes` | Int64 | Made field goals in the bucket. |
| `rate` | Float64 | Field-goal percentage in the bucket as a fraction, successes / attempts, with no smoothing. |
| `epa_per_att` | Float64 | Null on every row; only the football curves of the shared contract use it. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2019 | 63,910 | 2026-12-27 10:22:35 UTC |
| 2020 | 92,648 | 2026-12-27 10:23:28 UTC |
| 2021 | 85,610 | 2026-12-27 10:24:22 UTC |
| 2022 | 103,085 | 2026-12-27 10:25:18 UTC |
| 2023 | 104,434 | 2026-12-27 10:26:38 UTC |
| 2024 | 103,896 | 2026-12-27 10:27:39 UTC |
| 2025 | 104,327 | 2026-12-27 10:28:45 UTC |
| 2026 | 103,695 | 2026-12-22 10:19:21 UTC |
| 2027 | 83,996 | 2026-12-28 18:06:42 UTC |
