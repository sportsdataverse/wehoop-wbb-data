# `player_box`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_03_player_box_creation.py`](../../python/espn_wbb_03_player_box_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) |
| **File stem** | `player_box_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2004–2027 (24 seasons) |
| **Last published** | 2027-01-01 (newest release asset) |
| **Tag created** | 2023-03-30 |
| **Release assets** | 76 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_player_box()` |
| **Python** | `sportsdataverse.wbb.load_wbb_player_boxscore()` |

## Join keys

| column | joins to |
|---|---|
| `game_id` | ESPN game id. `schedules` has one row per game; `pbp`, `shots`, `team_box`, `player_box`, `game_rosters` and `officials` key on it. `schedule_crosswalk.espn_game_id` maps it to Fox / Yahoo game ids. |
| `athlete_id` | ESPN athlete id. `player_core` holds identity + bio; `player_box`, `rosters`, `player_season_stats` and `game_rosters` key on it. `player_crosswalk.espn_athlete_id` maps it to Fox / Yahoo player ids. |
| `team_id` | ESPN team id. Shared by every ESPN dataset here; `team_crosswalk.espn_team_id` maps it to Fox / Yahoo team ids. |
| `opponent_team_id` | ESPN team id; the same id in every ESPN dataset here (joins `team_id`). |

## Automation

`.github/workflows/daily_wbb.yml` — cron 07:00 UTC in season (late Oct, Nov–Dec, Jan–Mar, early Apr), plus `repository_dispatch` from `wehoop-wbb-raw`. Runs `scripts/daily_wbb_data_processor.sh` (`-l python` default, `-l R` rollback).

## Columns

| col_name | type | description |
|---|---|---|
| `game_id` | Int32 | ESPN game identifier; the join key across every per-game dataset. Int32. |
| `season` | Int64 | Season end-year (2026 = the 2025-26 season). |
| `season_type` | Int64 | ESPN season segment code -- 2 regular season, 3 postseason. |
| `game_date` | Date | Calendar date of the game. |
| `game_date_time` | Datetime(time_unit='us', time_zone='America/New_York') | Tip-off timestamp in US Eastern time. |
| `athlete_id` | Int32 | ESPN numeric identifier for the athlete. |
| `athlete_display_name` | String | Athlete's full display name. |
| `team_id` | Int32 | ESPN numeric identifier for the team. |
| `team_name` | String | Team nickname (e.g. "Bruins"). |
| `team_location` | String | School or city the team represents (e.g. "UCLA"). |
| `team_short_display_name` | String | Shortened team display name. |
| `minutes` | Float64 | Minutes played. |
| `field_goals_made` | Int64 | Field goals made. |
| `field_goals_attempted` | Int64 | Field goals attempted. |
| `three_point_field_goals_made` | Int64 | Three-point field goals made. |
| `three_point_field_goals_attempted` | Int64 | Three-point field goals attempted. |
| `free_throws_made` | Int64 | Free throws made. |
| `free_throws_attempted` | Int64 | Free throws attempted. |
| `offensive_rebounds` | Int64 | Rebounds collected on the offensive end. |
| `defensive_rebounds` | Int64 | Rebounds collected on the defensive end. |
| `rebounds` | Int64 | Total rebounds. |
| `assists` | Int64 | Assists recorded. |
| `steals` | Int64 | Steals recorded. |
| `blocks` | Int64 | Blocked shots recorded. |
| `turnovers` | Int64 | Turnovers committed. |
| `fouls` | Int64 | Personal fouls committed. |
| `points` | Int64 | Points scored. |
| `starter` | Boolean | Whether the athlete started the game. |
| `ejected` | Boolean | Whether the athlete was ejected. |
| `did_not_play` | Boolean | Whether the athlete was available but did not play. |
| `active` | Boolean | ESPN active flag. A false value can occur with positive minutes. For participation, check did_not_play and minutes in player_box. |
| `athlete_jersey` | String | Athlete's jersey number, as a string to preserve leading zeros. |
| `athlete_short_name` | String | Athlete's abbreviated name (first initial plus surname). |
| `athlete_headshot_href` | String | URL of the athlete's ESPN headshot image. |
| `athlete_position_name` | String | Athlete's full position name (e.g. "Forward"). |
| `athlete_position_abbreviation` | String | Athlete's position abbreviation (e.g. "F"). |
| `team_display_name` | String | Full team name including nickname (e.g. "UCLA Bruins"). |
| `team_uid` | String | ESPN universal id for the team. |
| `team_slug` | String | URL slug for the team on espn.com. |
| `team_logo` | String | URL of the team's ESPN logo image. |
| `team_abbreviation` | String | Team abbreviation (e.g. "UCLA"). |
| `team_color` | String | Primary team colour as a hex string, without the leading '#'. |
| `team_alternate_color` | String | Secondary team colour as a hex string, without the leading '#'. |
| `home_away` | String | Whether the athlete's team was the home or away side. |
| `team_winner` | Boolean | Whether this team won the game. |
| `team_score` | Int64 | Final points scored by this team. |
| `opponent_team_id` | Int32 | ESPN team id of the opponent in this game. |
| `opponent_team_name` | String | Opponent nickname. |
| `opponent_team_location` | String | School or city the opponent represents. |
| `opponent_team_display_name` | String | Full opponent name including nickname. |
| `opponent_team_abbreviation` | String | Opponent abbreviation. |
| `opponent_team_logo` | String | URL of the opponent's ESPN logo image. |
| `opponent_team_color` | String | Opponent primary colour as a hex string. |
| `opponent_team_alternate_color` | String | Opponent secondary colour as a hex string. |
| `opponent_team_score` | Int64 | Final points scored by the opponent. |
| `sc_fga` | Int64 | Second-chance field-goal attempts (a missed end-of-period heave left out, as the box leaves it out); a player's are the attempts the player took. |
| `sc_fgm` | Int64 | Second-chance field goals made. |
| `sc_fg3a` | Int64 | Second-chance three-point attempts. |
| `sc_fg3m` | Int64 | Second-chance threes made. |
| `sc_fta` | Int64 | Second-chance free-throw attempts. |
| `sc_ftm` | Int64 | Second-chance free throws made. |
| `sc_fg_pts` | Int64 | Second-chance field-goal points: 2 * sc_fgm + sc_fg3m. |
| `sc_ft_pts` | Int64 | Second-chance free-throw points: sc_ftm. |
| `sc_pts` | Int64 | Second-chance points. Team box: from the running score (the rise of the offense's highest score so far on each second-chance play), the game story's second_chance_points. Player box: sc_fg_pts + sc_ft_pts. |
| `sc_ast` | Int64 | Assisted second-chance field goals (the make's text credits an assist and names the passer, athlete_id_2); a player's are the passes the player made. |
| `sc_fg_pct` | Float64 | sc_fgm / sc_fga; null without an attempt. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2004 | 610 | 2026-12-11 15:45:05 UTC |
| 2005 | 1,161 | 2026-12-11 15:48:38 UTC |
| 2006 | 2,301 | 2026-12-11 15:53:43 UTC |
| 2007 | 4,452 | 2026-12-11 16:00:27 UTC |
| 2008 | 17,461 | 2026-12-11 16:16:30 UTC |
| 2009 | 12,648 | 2026-12-11 16:34:41 UTC |
| 2010 | 12,791 | 2026-12-11 16:46:27 UTC |
| 2011 | 12,235 | 2026-12-11 16:54:51 UTC |
| 2012 | 14,452 | 2026-12-11 17:02:01 UTC |
| 2013 | 18,239 | 2026-12-11 17:13:52 UTC |
| 2014 | 46,653 | 2026-12-11 17:25:26 UTC |
| 2015 | 44,019 | 2026-12-11 17:37:22 UTC |
| 2016 | 50,550 | 2026-12-11 17:49:11 UTC |
| 2017 | 146,471 | 2026-12-11 19:22:35 UTC |
| 2018 | 147,076 | 2026-12-11 19:36:20 UTC |
| 2019 | 150,361 | 2026-12-11 19:49:32 UTC |
| 2020 | 155,640 | 2026-12-11 20:07:17 UTC |
| 2021 | 108,785 | 2026-12-11 20:38:14 UTC |
| 2022 | 163,485 | 2026-12-11 21:18:53 UTC |
| 2023 | 164,768 | 2026-12-11 22:22:46 UTC |
| 2024 | 167,412 | 2026-12-11 23:13:58 UTC |
| 2025 | 174,557 | 2026-12-22 08:36:17 UTC |
| 2026 | 168,228 | 2026-12-12 00:44:37 UTC |
| 2027 | 78,846 | 2027-01-01 15:54:50 UTC |
