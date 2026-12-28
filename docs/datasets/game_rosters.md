# `game_rosters`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_11_game_rosters_creation.py`](../../python/espn_wbb_11_game_rosters_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) |
| **File stem** | `game_rosters_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2004–2027 (9 seasons, non-contiguous) |
| **Last published** | 2026-12-28 (newest release asset) |
| **Tag created** | 2026-05-11 |
| **Release assets** | 77 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_game_rosters()` |
| **Python** | `sportsdataverse.wbb.load_wbb_game_rosters()` |

## Join keys

| column | joins to |
|---|---|
| `game_id` | ESPN game id. `schedules` has one row per game; `pbp`, `shots`, `team_box`, `player_box`, `game_rosters` and `officials` key on it. `schedule_crosswalk.espn_game_id` maps it to Fox / Yahoo game ids. |
| `team_id` | ESPN team id. Shared by every ESPN dataset here; `team_crosswalk.espn_team_id` maps it to Fox / Yahoo team ids. |
| `athlete_id` | ESPN athlete id. `player_core` holds identity + bio; `player_box`, `rosters`, `player_season_stats` and `game_rosters` key on it. `player_crosswalk.espn_athlete_id` maps it to Fox / Yahoo player ids. |

## Automation

`.github/workflows/daily_wbb.yml` — cron 07:00 UTC in season (late Oct, Nov–Dec, Jan–Mar, early Apr), plus `repository_dispatch` from `wehoop-wbb-raw`. Runs `scripts/daily_wbb_data_processor.sh` (`-l python` default, `-l R` rollback).

## Columns

| col_name | type | description |
|---|---|---|
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `game_id` | Int32 | ESPN game identifier; the join key across every per-game dataset. Int32. |
| `team_id` | Int32 | ESPN numeric identifier for the team. |
| `team_slug` | String | URL slug for the team on espn.com. |
| `team_abbreviation` | String | Team abbreviation (e.g. "UCLA"). |
| `team_display_name` | String | Full team name including nickname (e.g. "UCLA Bruins"). |
| `home_away` | String | Whether the athlete's team was the home or away side. |
| `athlete_id` | Int32 | ESPN numeric identifier for the athlete. |
| `athlete_uid` | String | ESPN universal id for the athlete (e.g. "s:40~l:54~a:5315009"). |
| `athlete_guid` | String | ESPN global GUID for the athlete, stable across seasons. |
| `athlete_display_name` | String | Athlete's full display name. |
| `athlete_short_name` | String | Athlete's abbreviated name (first initial plus surname). |
| `athlete_first_name` | String | Athlete's given name. |
| `athlete_last_name` | String | Athlete's family name. |
| `athlete_jersey` | String | Athlete's jersey number, as a string to preserve leading zeros. |
| `athlete_position` | String | Athlete's position abbreviation. |
| `athlete_headshot` | String | URL of the athlete's ESPN headshot image. |
| `starter` | Boolean | Whether the athlete started the game. |
| `did_not_play` | Boolean | Whether the athlete was available but did not play. |
| `active` | Boolean | ESPN active flag. A false value can occur with positive minutes. For participation, check did_not_play and minutes in player_box. |
| `ejected` | Boolean | Whether the athlete was ejected. |
| `reason` | String | ESPN's stated reason the athlete did not play, when given. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2004 | 620 | 2026-07-16 22:08:47 UTC |
| 2005 | 1,181 | 2026-07-16 22:32:14 UTC |
| 2006 | 2,401 | 2026-07-16 23:49:14 UTC |
| 2007 | 5,024 | 2026-07-16 23:56:42 UTC |
| 2023 | 164,784 | 2026-11-13 11:02:15 UTC |
| 2024 | 167,412 | 2026-11-13 11:03:56 UTC |
| 2025 | 174,574 | 2026-12-22 09:18:48 UTC |
| 2026 | 168,228 | 2026-11-03 15:19:59 UTC |
| 2027 | 73,133 | 2026-12-28 12:30:08 UTC |
