# `percentiles`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_18_percentiles_creation.py`](../../python/espn_wbb_18_percentiles_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_percentiles`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_percentiles) |
| **File stem** | `percentiles_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2004–2027 (24 seasons) |
| **Last published** | 2026-12-23 (newest release asset) |
| **Tag created** | 2026-12-22 |
| **Release assets** | 76 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_percentiles()` |
| **Python** | `sportsdataverse.wbb.load_wbb_percentiles()` |

These loaders are in the GitHub versions of wehoop and sportsdataverse; they reach CRAN and PyPI with the next releases.

## Join keys

_No id columns._

## Automation

`.github/workflows/daily_wbb.yml` — the daily `-l python` run builds and publishes this dataset, unless the repository variable `SDV_PUBLISH_DERIVED` is `0`. `bash scripts/daily_wbb_data_processor.sh -s 2004 -e 2026 -l derived` (the workflow's `derived_only` input) builds and publishes past seasons. There is no R version.

## Columns

| col_name | type | description |
|---|---|---|
| `pctile` | Float64 | Rung of the ladder, 0.01 to 0.99. Every other cell is the value at that quantile of the season's team-games. |
| `pts` | Float64 | Points scored by a team in a game. |
| `possessions` | Float64 | Estimated possessions in the game. |
| `pace` | Float64 | Possessions per 40 minutes. |
| `off_rtg` | Float64 | Points scored per 100 possessions. |
| `net_rtg` | Float64 | Points scored minus points allowed, per 100 possessions. |
| `efg_pct` | Float64 | Effective field-goal percentage as a fraction, (FGM + 0.5 * 3PM) / FGA. |
| `ts_pct` | Float64 | True-shooting percentage as a fraction, points / (2 * (FGA + 0.44 * FTA)). |
| `fg_pct` | Float64 | Field-goal percentage as a fraction. |
| `fg2_pct` | Float64 | Two-point field-goal percentage as a fraction. |
| `fg3_pct` | Float64 | Three-point field-goal percentage as a fraction. |
| `ft_pct` | Float64 | Free-throw percentage as a fraction. |
| `fg3a_rate` | Float64 | Share of field-goal attempts that were threes. |
| `ft_rate` | Float64 | Free-throw attempts per field-goal attempt. |
| `tov_pct` | Float64 | Share of plays ending in a turnover. A high rung is a turnover-prone game, not a good one. |
| `orb_pct` | Float64 | Share of available offensive rebounds the team took. |
| `drb_pct` | Float64 | Share of available defensive rebounds the team took. |
| `ast_pct` | Float64 | Assists per made field goal; null before the season most box scores record assists. |
| `stl_pct` | Float64 | Steals per opponent possession. |
| `blk_pct` | Float64 | Blocks per opponent two-point attempt. |
| `reb` | Float64 | Total rebounds by a team in a game. |
| `ast` | Float64 | Assists by a team in a game. |
| `stl` | Float64 | Steals by a team in a game. |
| `blk` | Float64 | Blocks by a team in a game. |
| `tov` | Float64 | Turnovers by a team in a game. |
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `team_games` | Int64 | Team-games between Division I teams the ladder ranks. ESPN's box scores cover only part of the schedule before 2016-17. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2004 | 99 | 2026-12-22 10:04:13 UTC |
| 2005 | 99 | 2026-12-22 10:04:42 UTC |
| 2006 | 99 | 2026-12-22 10:05:15 UTC |
| 2007 | 99 | 2026-12-22 10:05:45 UTC |
| 2008 | 99 | 2026-12-22 10:06:15 UTC |
| 2009 | 99 | 2026-12-22 10:06:48 UTC |
| 2010 | 99 | 2026-12-22 10:07:19 UTC |
| 2011 | 99 | 2026-12-22 10:07:50 UTC |
| 2012 | 99 | 2026-12-22 10:08:26 UTC |
| 2013 | 99 | 2026-12-22 10:08:59 UTC |
| 2014 | 99 | 2026-12-22 10:09:38 UTC |
| 2015 | 99 | 2026-12-22 10:10:15 UTC |
| 2016 | 99 | 2026-12-22 10:10:51 UTC |
| 2017 | 99 | 2026-12-22 10:11:25 UTC |
| 2018 | 99 | 2026-12-22 10:12:06 UTC |
| 2019 | 99 | 2026-12-22 10:12:57 UTC |
| 2020 | 99 | 2026-12-22 10:14:02 UTC |
| 2021 | 99 | 2026-12-22 10:14:56 UTC |
| 2022 | 99 | 2026-12-22 10:15:52 UTC |
| 2023 | 99 | 2026-12-22 10:16:49 UTC |
| 2024 | 99 | 2026-12-22 10:17:44 UTC |
| 2025 | 99 | 2026-12-22 10:18:40 UTC |
| 2026 | 99 | 2026-12-22 10:19:36 UTC |
| 2027 | 99 | 2026-12-23 15:16:17 UTC |
