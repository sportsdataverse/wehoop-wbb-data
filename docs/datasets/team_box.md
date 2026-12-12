# `team_box`



| | |
|---|---|
| **Builder** | [`python/espn_wbb_02_team_box_creation.py`](../../python/espn_wbb_02_team_box_creation.py) |
| **Release tag** | [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) |
| **File stem** | `team_box_{season}.{parquet,csv,rds}` |
| **Seasons built** | 2004–2027 (24 seasons) |
| **Last published** | 2026-12-12 (newest release asset) |
| **Tag created** | 2023-03-30 |
| **Release assets** | 76 |

## Load it

| | |
|---|---|
| **R** | `wehoop::load_wbb_team_box()` |
| **Python** | `sportsdataverse.wbb.load_wbb_team_boxscore()` |

## Join keys

| column | joins to |
|---|---|
| `game_id` | ESPN game id. `schedules` has one row per game; `pbp`, `shots`, `team_box`, `player_box`, `game_rosters` and `officials` key on it. `schedule_crosswalk.espn_game_id` maps it to Fox / Yahoo game ids. |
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
| `team_id` | Int32 | ESPN numeric identifier for the team. |
| `team_uid` | String | ESPN universal id for the team. |
| `team_slug` | String | URL slug for the team on espn.com. |
| `team_location` | String | School or city the team represents (e.g. "UCLA"). |
| `team_name` | String | Team nickname (e.g. "Bruins"). |
| `team_abbreviation` | String | Team abbreviation (e.g. "UCLA"). |
| `team_display_name` | String | Full team name including nickname (e.g. "UCLA Bruins"). |
| `team_short_display_name` | String | Shortened team display name. |
| `team_color` | String | Primary team colour as a hex string, without the leading '#'. |
| `team_alternate_color` | String | Secondary team colour as a hex string, without the leading '#'. |
| `team_logo` | String | URL of the team's ESPN logo image. |
| `team_home_away` | String | Whether this team was the home or away side. |
| `team_score` | Int64 | Final points scored by this team. |
| `team_winner` | Boolean | Whether this team won the game. |
| `assists` | Int64 | Assists recorded. |
| `blocks` | Int64 | Blocked shots recorded. |
| `defensive_rebounds` | Int64 | Rebounds collected on the defensive end. |
| `fast_break_points` | String | Points scored in transition. |
| `field_goal_pct` | Float64 | Field goal percentage, 0-100. |
| `field_goals_made` | Int64 | Field goals made. |
| `field_goals_attempted` | Int64 | Field goals attempted. |
| `fouls` | Int64 | Personal fouls committed. |
| `free_throw_pct` | Float64 | Free throw percentage, 0-100. |
| `free_throws_made` | Int64 | Free throws made. |
| `free_throws_attempted` | Int64 | Free throws attempted. |
| `largest_lead` | String | Largest lead held during the game. |
| `lead_changes` | String | Number of times the lead changed hands. |
| `lead_percentage` | String | Share of game time this team led. |
| `offensive_rebounds` | Int64 | Rebounds collected on the offensive end. |
| `points_in_paint` | String | Points scored inside the paint. |
| `steals` | Int64 | Steals recorded. |
| `team_turnovers` | Int64 | Team turnovers as ESPN files them. 2009-2012: the team's whole turnover count (turnovers and total_turnovers are 0 in those seasons). 2013+: turnovers charged to the team rather than a player, already included in turnovers and total_turnovers. |
| `technical_fouls` | Int64 | Technical fouls committed. |
| `three_point_field_goal_pct` | Float64 | Three-point field goal percentage, 0-100. |
| `three_point_field_goals_made` | Int64 | Three-point field goals made. |
| `three_point_field_goals_attempted` | Int64 | Three-point field goals attempted. |
| `total_rebounds` | Int64 | Total rebounds (offensive plus defensive). |
| `total_technical_fouls` | Int64 | Total technical fouls, including bench and coaching technicals. |
| `total_turnovers` | Int64 | Total turnovers, including team turnovers. |
| `turnover_points` | String | Points scored off the opponent's turnovers. |
| `turnovers` | Int64 | Turnovers committed. |
| `opponent_team_id` | Int32 | ESPN team id of the opponent in this game. |
| `opponent_team_uid` | String | ESPN universal id for the opponent. |
| `opponent_team_slug` | String | URL slug for the opponent on espn.com. |
| `opponent_team_location` | String | School or city the opponent represents. |
| `opponent_team_name` | String | Opponent nickname. |
| `opponent_team_abbreviation` | String | Opponent abbreviation. |
| `opponent_team_display_name` | String | Full opponent name including nickname. |
| `opponent_team_short_display_name` | String | Shortened opponent display name. |
| `opponent_team_color` | String | Opponent primary colour as a hex string. |
| `opponent_team_alternate_color` | String | Opponent secondary colour as a hex string. |
| `opponent_team_logo` | String | URL of the opponent's ESPN logo image. |
| `opponent_team_score` | Int64 | Final points scored by the opponent. |
| `sc_poss` | Int64 | Possessions with an offensive rebound. |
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
| `sc_pts_unattributed` | Int64 | sc_pts - sc_fg_pts - sc_ft_pts: 0 unless the feed's running score and its plays disagree (a stale or corrected score row). |
| `sc_fg_pct` | Float64 | sc_fgm / sc_fga; null without an attempt. |
| `sc_fg3_pct` | Float64 | sc_fg3m / sc_fg3a; null without an attempt. |
| `sc_ft_pct` | Float64 | sc_ftm / sc_fta; null without an attempt. |
| `sc_ppp` | Float64 | Second-chance points per second-chance possession, sc_pts / sc_poss; null without one. |
| `opp_sc_poss` | Int64 | The opponent's sc_poss. |
| `opp_sc_fga` | Int64 | The opponent's sc_fga. |
| `opp_sc_fgm` | Int64 | The opponent's sc_fgm. |
| `opp_sc_fg3a` | Int64 | The opponent's sc_fg3a. |
| `opp_sc_fg3m` | Int64 | The opponent's sc_fg3m. |
| `opp_sc_fta` | Int64 | The opponent's sc_fta. |
| `opp_sc_ftm` | Int64 | The opponent's sc_ftm. |
| `opp_sc_fg_pts` | Int64 | The opponent's sc_fg_pts. |
| `opp_sc_ft_pts` | Int64 | The opponent's sc_ft_pts. |
| `opp_sc_pts` | Int64 | The opponent's sc_pts. |
| `opp_sc_ast` | Int64 | The opponent's sc_ast. |
| `opp_sc_fg_pct` | Float64 | The opponent's sc_fg_pct. |
| `opp_sc_ppp` | Float64 | The opponent's sc_ppp. |

## Coverage

| season | rows | built (UTC) |
|---:|---:|---|
| 2004 | 126 | 2026-12-11 15:44:24 UTC |
| 2005 | 230 | 2026-12-11 15:47:48 UTC |
| 2006 | 496 | 2026-12-11 15:52:07 UTC |
| 2007 | 928 | 2026-12-11 15:59:10 UTC |
| 2008 | 3,522 | 2026-12-11 16:12:09 UTC |
| 2009 | 2,590 | 2026-12-11 16:32:12 UTC |
| 2010 | 1,850 | 2026-12-11 16:45:14 UTC |
| 2011 | 1,462 | 2026-12-11 16:53:58 UTC |
| 2012 | 2,884 | 2026-12-11 17:01:11 UTC |
| 2013 | 3,662 | 2026-12-11 17:12:54 UTC |
| 2014 | 3,444 | 2026-12-11 17:24:31 UTC |
| 2015 | 3,186 | 2026-12-11 17:36:28 UTC |
| 2016 | 3,584 | 2026-12-11 17:48:14 UTC |
| 2017 | 10,484 | 2026-12-11 19:19:51 UTC |
| 2018 | 10,566 | 2026-12-11 19:34:51 UTC |
| 2019 | 10,732 | 2026-12-11 19:48:04 UTC |
| 2020 | 10,852 | 2026-12-11 20:05:22 UTC |
| 2021 | 7,646 | 2026-12-11 20:37:02 UTC |
| 2022 | 11,024 | 2026-12-11 21:16:00 UTC |
| 2023 | 11,630 | 2026-12-11 22:20:24 UTC |
| 2024 | 11,796 | 2026-12-11 23:12:09 UTC |
| 2025 | 11,252 | 2026-12-11 23:57:36 UTC |
| 2026 | 12,058 | 2026-11-03 15:11:25 UTC |
| 2027 | 4,120 | 2026-12-12 00:38:33 UTC |
