# `player_season_stats`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_08_player_season_stats_creation.py`](../../python/espn_wbb_08_player_season_stats_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) |
| **File stem** | `player_season_stats_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2010–2027 (18 seasons) |
| **Last published** | 2026-12-26 (newest release asset) |
| **Tag created** | 2026-05-11 |
| **Release assets** | 59 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_player_stats()` |
| **Python** | `sportsdataverse.wbb.load_wbb_player_season_stats()` |

## Join keys

| column | joins to |
|---|---|
| `athlete_id` | ESPN athlete id. `player_core` holds identity + bio; `player_box`, `rosters`, `player_season_stats` and `game_rosters` key on it. `player_crosswalk.espn_athlete_id` maps it to Fox / Yahoo player ids. |
| `team_id` | ESPN team id. Shared by every ESPN dataset here; `team_crosswalk.espn_team_id` maps it to Fox / Yahoo team ids. |

## Automation

`.github/workflows/daily_wbb.yml` — cron 07:00 UTC in season (late Oct, Nov–Dec, Jan–Mar, early Apr), plus `repository_dispatch` from `wehoop-wbb-raw`. Runs `scripts/daily_wbb_data_processor.sh` (`-l python` default, `-l R` rollback).

## Columns

| col_name | type | description |
|---|---|---|
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `athlete_id` | Int32 | ESPN numeric identifier for the athlete. |
| `athlete_display_name` | String | Athlete's full display name. |
| `athlete_first_name` | String | Athlete's given name. |
| `athlete_last_name` | String | Athlete's family name. |
| `athlete_position_abbreviation` | String | Athlete's position abbreviation (e.g. "F"). |
| `athlete_jersey` | String | Athlete's jersey number, as a string to preserve leading zeros. |
| `team_id` | Int32 | ESPN numeric identifier for the team. |
| `team_display_name` | String | Full team name including nickname (e.g. "UCLA Bruins"). |
| `category` | String | Statistic grouping the row belongs to (e.g. "averages", "totals"). |
| `stat_label` | String | Short statistic label (e.g. "GP"). |
| `stat_name` | String | Machine-readable statistic key (e.g. "gamesPlayed"). |
| `stat_display_name` | String | Statistic name formatted for display. |
| `stat_description` | String | Human-readable description of the statistic. |
| `display_value` | String | Statistic value formatted for display, as published by ESPN. |
| `value` | Float64 | Numeric value of the statistic. |
| `stat_source` | String | Where this value comes from: 'espn' (ESPN's own season line) or 'player_box' (counted from the season's box scores: double-doubles and triple-doubles where ESPN's count is too low, and stats or players ESPN leaves out). |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2010 | 93,407 | 2026-12-25 09:03:46 UTC |
| 2011 | 81,008 | 2026-12-25 09:04:12 UTC |
| 2012 | 98,354 | 2026-12-25 09:04:33 UTC |
| 2013 | 106,613 | 2026-12-25 09:04:55 UTC |
| 2014 | 167,651 | 2026-12-25 09:05:20 UTC |
| 2015 | 167,101 | 2026-12-25 09:05:47 UTC |
| 2016 | 178,162 | 2026-12-25 09:06:13 UTC |
| 2017 | 195,293 | 2026-12-25 09:06:39 UTC |
| 2018 | 187,377 | 2026-12-25 09:07:03 UTC |
| 2019 | 192,321 | 2026-12-25 09:07:40 UTC |
| 2020 | 286,182 | 2026-12-25 09:08:07 UTC |
| 2021 | 230,424 | 2026-12-25 09:08:52 UTC |
| 2022 | 310,296 | 2026-12-25 09:09:34 UTC |
| 2023 | 305,076 | 2026-12-25 09:10:05 UTC |
| 2024 | 323,121 | 2026-12-25 09:10:35 UTC |
| 2025 | 434,328 | 2026-12-25 09:11:06 UTC |
| 2026 | 346,815 | 2026-12-25 09:11:37 UTC |
| 2027 | 441,924 | 2026-12-26 14:18:26 UTC |
