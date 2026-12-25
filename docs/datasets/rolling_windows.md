# `rolling_windows`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_16_rolling_windows_creation.py`](../../python/espn_wbb_16_rolling_windows_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_rolling_windows`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rolling_windows) |
| **File stem** | `rolling_windows_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2004–2027 (24 seasons) |
| **Last published** | 2026-12-25 (newest release asset) |
| **Tag created** | 2026-12-22 |
| **Release assets** | 76 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_rolling_windows()` |
| **Python** | `sportsdataverse.wbb.load_wbb_rolling_windows()` |

These loaders are in the GitHub versions of wehoop and sportsdataverse; they reach CRAN and PyPI with the next releases.

## Join keys

| column | joins to |
|---|---|
| `entity_id` | ESPN athlete id as text; cast it to an integer to join `athlete_id`. |
| `team_id` | ESPN team id as text; cast it to an integer to join `team_id`. |

## Automation

`.github/workflows/daily_wbb.yml` — the daily `-l python` run builds and publishes this dataset, unless the repository variable `SDV_PUBLISH_DERIVED` is `0`. `bash scripts/daily_wbb_data_processor.sh -s 2004 -e 2026 -l derived` (the workflow's `derived_only` input) builds and publishes past seasons. There is no R version.

## Columns

| col_name | type | description |
|---|---|---|
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `entity_type` | String | Which aggregate the row is: "league", "team" or "player" on metric_curves; always "player" on rolling_windows. |
| `entity_id` | String | ESPN athlete id of the shooter, as text. It follows the player across seasons and schools. |
| `entity_name` | String | Shooter's name from the play-by-play; ESPN left it out of about a quarter of the shots from 2004 to 2013, so it can be null there. |
| `team_id` | String | ESPN team id of the shooter's latest counted attempt through the season, as text. |
| `metric` | String | What the row measures: "fg_pct" or "fg3_pct" on rolling_windows, "fg_pct_by_shot_distance" on metric_curves. |
| `window_unit` | String | What the window counts: "fga" (every field-goal attempt) or "fg3a" (three-point attempts), regular season and postseason. |
| `window_n` | Int64 | Window size in attempts (50 or 200), not games. |
| `cur` | Float64 | Make rate over the player's last n attempts through the season (the current window). |
| `prev` | Float64 | Make rate over the window_n attempts just before the current window; null unless that whole window exists. |
| `season_start` | Float64 | Make rate over the last window_n attempts before the season began; null unless the player had taken that many by then. |
| `career_baseline` | Float64 | Make rate over every recorded attempt (2003-04 on) before the current window; null unless there are at least window_n of them. |
| `delta_prev` | Float64 | cur - prev; null when either side is null. |
| `delta_season` | Float64 | cur - season_start; null when either side is null. |
| `delta_career` | Float64 | cur - career_baseline; null when either side is null. |
| `delta_prev_rank` | Int64 | Rank of delta_prev among the season's qualified rows of the same window, 1 = biggest riser; ties share the lowest rank. |
| `n` | Int64 | Attempts the current window holds -- window_n, or fewer for a player who has not taken that many. |
| `qualified` | Boolean | True when n equals window_n. Filter on it before ranking players. |
| `last_event_date` | Date | Date of the player's latest counted attempt through the season. |
| `as_of_date` | Date | Date of the latest counted attempt in the league that season, the date the windows are current through. |
| `id_source` | String | Whose player ids `entity_id` holds -- "espn" on rolling_windows, "ncaa" (stats.ncaa.org) on metric_curves. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2004 | 1,886 | 2026-12-22 10:04:00 UTC |
| 2005 | 2,412 | 2026-12-22 10:04:28 UTC |
| 2006 | 4,226 | 2026-12-22 10:05:01 UTC |
| 2007 | 7,220 | 2026-12-22 10:05:31 UTC |
| 2008 | 13,538 | 2026-12-22 10:06:01 UTC |
| 2009 | 12,626 | 2026-12-22 10:06:35 UTC |
| 2010 | 10,670 | 2026-12-22 10:07:05 UTC |
| 2011 | 8,092 | 2026-12-22 10:07:37 UTC |
| 2012 | 12,614 | 2026-12-22 10:08:11 UTC |
| 2013 | 13,592 | 2026-12-22 10:08:45 UTC |
| 2014 | 12,440 | 2026-12-22 10:09:20 UTC |
| 2015 | 12,152 | 2026-12-22 10:09:59 UTC |
| 2016 | 13,388 | 2026-12-22 10:10:34 UTC |
| 2017 | 13,584 | 2026-12-22 10:11:10 UTC |
| 2018 | 13,572 | 2026-12-22 10:11:50 UTC |
| 2019 | 13,612 | 2026-12-22 10:12:25 UTC |
| 2020 | 16,422 | 2026-12-22 10:13:24 UTC |
| 2021 | 16,052 | 2026-12-22 10:14:23 UTC |
| 2022 | 17,604 | 2026-12-22 10:15:18 UTC |
| 2023 | 17,440 | 2026-12-22 10:16:14 UTC |
| 2024 | 17,340 | 2026-12-22 10:17:11 UTC |
| 2025 | 17,644 | 2026-12-22 10:18:07 UTC |
| 2026 | 17,548 | 2026-12-22 10:19:03 UTC |
| 2027 | 17,222 | 2026-12-25 12:52:19 UTC |
