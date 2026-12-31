# **wehoop-wbb-data** <a href='https://wehoop.sportsdataverse.org/'><img alt="wehoop hex logo" src='https://raw.githubusercontent.com/sportsdataverse/wehoop/main/logo.png' align="right" width="20%" min-width="100px"/></a>

**Season-level ESPN women's college basketball data (schedules, play-by-play, shots, box scores, rosters and more), rebuilt daily in season and read by the `wehoop` R package and `sportsdataverse` for Python.**

<!-- badges: start -->

[![daily build](https://img.shields.io/github/actions/workflow/status/sportsdataverse/wehoop-wbb-data/daily_wbb.yml?branch=main&label=daily%20build&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/daily_wbb.yml?query=branch%3Amain)
[![tests](https://img.shields.io/github/actions/workflow/status/sportsdataverse/wehoop-wbb-data/tests.yml?branch=main&label=tests&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/tests.yml?query=branch%3Amain)
[![orphan scripts](https://img.shields.io/github/actions/workflow/status/sportsdataverse/wehoop-wbb-data/orphan_scripts.yml?branch=main&label=orphan%20scripts&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/orphan_scripts.yml?query=branch%3Amain)
[![R and Python parity](https://img.shields.io/github/actions/workflow/status/sportsdataverse/wehoop-wbb-data/weekly_output_parity.yml?branch=main&label=R%20and%20Python%20parity&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/weekly_output_parity.yml?query=branch%3Amain)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-blue.svg?style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/blob/main/LICENSE)
[![Contributors](https://img.shields.io/github/contributors/sportsdataverse/wehoop-wbb-data?style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data/graphs/contributors)
[![GitHub stars](https://img.shields.io/github/stars/sportsdataverse/wehoop-wbb-data?logo=github&style=for-the-badge)](https://github.com/sportsdataverse/wehoop-wbb-data)
[![X Follow](https://img.shields.io/twitter/follow/SportsDataverse?color=blue&label=%40SportsDataverse&logo=x&style=for-the-badge)](https://x.com/SportsDataverse)

<!-- badges: end -->

## **wehoop ESPN WBB workflow diagram**

[`wehoop-wbb-raw`](https://github.com/sportsdataverse/wehoop-wbb-raw) scrapes ESPN and stores one JSON file per game. This repository compiles
those files into one table per season and publishes them as GitHub releases on
[`sportsdataverse-data`](https://github.com/sportsdataverse/sportsdataverse-data/releases).

```mermaid
  graph LR;
    A[wehoop-wbb-raw]-->B[wehoop-wbb-data];
    B[wehoop-wbb-data]-->C1[espn_womens_college_basketball_schedules];
    B[wehoop-wbb-data]-->C2[espn_womens_college_basketball_pbp];
    B[wehoop-wbb-data]-->C3[espn_womens_college_basketball_team_boxscores];
    B[wehoop-wbb-data]-->C4[espn_womens_college_basketball_player_boxscores];
    B[wehoop-wbb-data]-->C5[espn_womens_college_basketball_rosters];
    B[wehoop-wbb-data]-->C6[espn_womens_college_basketball_game_rosters];
    B[wehoop-wbb-data]-->C7[espn_womens_college_basketball_player_core];
    B[wehoop-wbb-data]-->C8[espn_womens_college_basketball_player_season_stats];
    B[wehoop-wbb-data]-->C9[espn_womens_college_basketball_team_season_stats];
    B[wehoop-wbb-data]-->C10[espn_womens_college_basketball_standings];
    B[wehoop-wbb-data]-->C11[espn_womens_college_basketball_officials];
    B[wehoop-wbb-data]-->C12[espn_womens_college_basketball_shots];
    B[wehoop-wbb-data]-->C13[wbb_crosswalk];
```

```mermaid
flowchart TB;
    subgraph A[wehoop-wbb-raw];
        direction TB;
        A0[scripts/daily_wbb_scraper.sh]-->A1[python/espn_wbb_00_all_scrape.py];
        A1[python/espn_wbb_00_all_scrape.py]-->A2[python/espn_wbb_01_schedules_scrape.py];
        A2[python/espn_wbb_01_schedules_scrape.py]-->A3[python/espn_wbb_02_pbp_scrape.py];
        A3[python/espn_wbb_02_pbp_scrape.py]-->A4[python/espn_wbb_03_standings_scrape.py];
        A4[python/espn_wbb_03_standings_scrape.py]-->A5[python/espn_wbb_04_game_rosters_scrape.py];
        A5[python/espn_wbb_04_game_rosters_scrape.py]-->A6[python/espn_wbb_06_player_season_stats_scrape.py];
        A6[python/espn_wbb_06_player_season_stats_scrape.py]-->A7[python/espn_wbb_07_team_season_stats_scrape.py];
        A7[python/espn_wbb_07_team_season_stats_scrape.py]-->A8[python/espn_wbb_08_team_rosters_scrape.py];
        A8[python/espn_wbb_08_team_rosters_scrape.py]-->A9[python/espn_wbb_09_player_core_scrape.py];
        A9[python/espn_wbb_09_player_core_scrape.py]-->A10[python/espn_wbb_10_officials_scrape.py];
        A10[python/espn_wbb_10_officials_scrape.py]-->A11[python/espn_wbb_99_schedule_master_creation.py];
    end;

    subgraph B[wehoop-wbb-data];
        direction TB;
        B0[scripts/daily_wbb_data_processor.sh]-->B1[python/espn_wbb_01_pbp_creation.py];
        B1[python/espn_wbb_01_pbp_creation.py]-->B2[python/espn_wbb_02_team_box_creation.py];
        B2[python/espn_wbb_02_team_box_creation.py]-->B3[python/espn_wbb_03_player_box_creation.py];
        B3[python/espn_wbb_03_player_box_creation.py]-->B4[python/espn_wbb_04_player_core_creation.py];
        B4[python/espn_wbb_04_player_core_creation.py]-->B5[python/espn_wbb_05_schedules_creation.py];
        B5[python/espn_wbb_05_schedules_creation.py]-->B6[python/espn_wbb_06_shots_creation.py];
        B6[python/espn_wbb_06_shots_creation.py]-->B7[python/espn_wbb_07_rosters_creation.py];
        B7[python/espn_wbb_07_rosters_creation.py]-->B8[python/espn_wbb_08_player_season_stats_creation.py];
        B8[python/espn_wbb_08_player_season_stats_creation.py]-->B9[python/espn_wbb_09_team_season_stats_creation.py];
        B9[python/espn_wbb_09_team_season_stats_creation.py]-->B10[python/espn_wbb_10_standings_creation.py];
        B10[python/espn_wbb_10_standings_creation.py]-->B11[python/espn_wbb_11_game_rosters_creation.py];
        B11[python/espn_wbb_11_game_rosters_creation.py]-->B12[python/espn_wbb_12_officials_creation.py];
        B12[python/espn_wbb_12_officials_creation.py]-->B13[python/espn_wbb_13_team_crosswalk_creation.py];
        B13[python/espn_wbb_13_team_crosswalk_creation.py]-->B14[python/espn_wbb_14_schedule_crosswalk_creation.py];
        B14[python/espn_wbb_14_schedule_crosswalk_creation.py]-->B15[python/espn_wbb_15_player_crosswalk_creation.py];
        B15[python/espn_wbb_15_player_crosswalk_creation.py]-->B99[python/espn_wbb_99_schedule_master_creation.py];
        B99[python/espn_wbb_99_schedule_master_creation.py]-->B16[python/espn_wbb_16_rolling_windows_creation.py];
        B16[python/espn_wbb_16_rolling_windows_creation.py]-->B17[python/espn_wbb_17_metric_curves_creation.py];
        B17[python/espn_wbb_17_metric_curves_creation.py]-->B18[python/espn_wbb_18_percentiles_creation.py];
    end;

    subgraph C[sportsdataverse-data Releases];
        direction TB;
        C1[espn_womens_college_basketball_schedules];
        C2[espn_womens_college_basketball_pbp];
        C3[espn_womens_college_basketball_team_boxscores];
        C4[espn_womens_college_basketball_player_boxscores];
        C5[espn_womens_college_basketball_rosters];
        C6[espn_womens_college_basketball_game_rosters];
        C7[espn_womens_college_basketball_player_core];
        C8[espn_womens_college_basketball_player_season_stats];
        C9[espn_womens_college_basketball_team_season_stats];
        C10[espn_womens_college_basketball_standings];
        C11[espn_womens_college_basketball_officials];
        C12[espn_womens_college_basketball_shots];
        C13[wbb_crosswalk];
    end;

    A-->B;
    B-->C;
```

`scripts/daily_wbb_scraper.sh` and `scripts/daily_wbb_data_processor.sh` are the
daily drivers (the `00` role); stage numbers are intended build order, not run order.
On the raw side `05` (draft) is WNBA-only and intentionally vacant;
`espn_wbb_00_all_scrape.py` sweeps every stage in one call.

## **What it produces**

Each release holds one file per season, as `parquet`, `csv` and `rds`; the ratings, player value and adjustment ledger releases are `parquet` only. A season is the year it ends in: 2027 is 2026-27.

| Release tag | What it holds | Seasons | R | Python |
|---|---|---|---|---|
| [`espn_womens_college_basketball_schedules`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules) | One row per game: date, teams, venue, score and status | 2001 to current | `load_wbb_schedule()`, `load_wbb_games()` | `load_wbb_schedule()` |
| [`espn_womens_college_basketball_pbp`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp) | Every play, with score and clock | 2004 to current | `load_wbb_pbp()` | `load_wbb_pbp()` |
| [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) | One row per team per game | 2004 to current | `load_wbb_team_box()` | `load_wbb_team_boxscore()` |
| [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) | One row per player per game | 2004 to current | `load_wbb_player_box()` | `load_wbb_player_boxscore()` |
| [`espn_womens_college_basketball_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rosters) | Team rosters | 2026 to current | `load_wbb_rosters()` | `load_wbb_rosters()` |
| [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) | Who was on each team's roster for each game | 2004 to current | `load_wbb_game_rosters()` | `load_wbb_game_rosters()` |
| [`espn_womens_college_basketball_officials`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_officials) | The officials who worked each game | 2014 to current | `load_wbb_officials()` | `load_wbb_officials()` |
| [`espn_womens_college_basketball_player_core`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_core) | One row per player: name, position, height, weight, birth date | 2004 to current | `load_wbb_player_core()` | `load_wbb_player_core()` |
| [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) | Season statistics by player | 2010 to current | `load_wbb_player_stats()` | `load_wbb_player_season_stats()` |
| [`espn_womens_college_basketball_team_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_season_stats) | Season statistics by team | 2010 to current | `load_wbb_team_stats()` | `load_wbb_team_season_stats()` |
| [`espn_womens_college_basketball_standings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_standings) | Season standings | 2001 to current | `load_wbb_standings()` | `load_wbb_standings()` |
| [`espn_womens_college_basketball_shots`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_shots) | Every shot, with its location | 2004 to current | `load_wbb_shots()` | `load_wbb_shots()` |
| [`espn_womens_college_basketball_percentiles`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_percentiles) | The 1st to 99th percentile of team-game rates in each season, for example turnover rate | 2004 to current | `load_wbb_percentiles()` | `load_wbb_percentiles()` |
| [`espn_womens_college_basketball_rolling_windows`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rolling_windows) | Each shooter's last 50 and 200 attempts against the ones before | 2004 to current | `load_wbb_rolling_windows()` | `load_wbb_rolling_windows()` |
| [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | Links between ESPN, Bart Torvik and Fox Sports ids for teams, games and players | 2002 to current | `load_wbb_team_crosswalk()`, `load_wbb_schedule_crosswalk()`, `load_wbb_player_crosswalk()` | `load_wbb_player_crosswalk()`, `load_wbb_schedule_crosswalk()`, `load_wbb_team_crosswalk()` |
| [`ncaa_wbb_metric_curves`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/ncaa_wbb_metric_curves) | Field-goal percentage by shot distance, from stats.ncaa.org shots | 2019 to current | `load_ncaa_wbb_metric_curves()` | `load_ncaa_wbb_metric_curves()` |
| [`wbb_ratings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_ratings) | Opponent-adjusted offense, defense and tempo by team | 2009 to current | `load_wbb_ratings()` | `load_wbb_ratings()` |
| [`wbb_player_value`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_player_value) | Box plus/minus by player | 2014 to current | `load_wbb_player_value()` | `load_wbb_player_value()` |
| [`wbb_team_adjustment_ledger`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_team_adjustment_ledger) | What each game added to a team's adjusted rating | 2017 to current | `load_wbb_team_adjustment_ledger()` | `load_wbb_team_adjustment_ledger()` |

Some loaders are in the GitHub versions of the packages and reach CRAN and PyPI with the next releases.

### **Dataset inventory**

The build scripts, their data dictionaries and when each dataset was last published:

<!-- BEGIN GENERATED: datasets -->
| Script | Dataset | Release tag | Last published |
|---|---|---|---|
| [`python/espn_wbb_01_pbp_creation.py`](python/espn_wbb_01_pbp_creation.py) | [`pbp`](docs/datasets/pbp.md) | [`espn_womens_college_basketball_pbp`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp) | 2026-12-31 |
| [`python/espn_wbb_02_team_box_creation.py`](python/espn_wbb_02_team_box_creation.py) | [`team_box`](docs/datasets/team_box.md) | [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) | 2026-12-31 |
| [`python/espn_wbb_03_player_box_creation.py`](python/espn_wbb_03_player_box_creation.py) | [`player_box`](docs/datasets/player_box.md) | [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) | 2026-12-31 |
| [`python/espn_wbb_04_player_core_creation.py`](python/espn_wbb_04_player_core_creation.py) | [`player_core`](docs/datasets/player_core.md) | [`espn_womens_college_basketball_player_core`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_core) | 2026-12-30 |
| [`python/espn_wbb_05_schedules_creation.py`](python/espn_wbb_05_schedules_creation.py) | [`schedules`](docs/datasets/schedules.md) | [`espn_womens_college_basketball_schedules`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules) | 2026-12-31 |
| [`python/espn_wbb_06_shots_creation.py`](python/espn_wbb_06_shots_creation.py) | [`shots`](docs/datasets/shots.md) | [`espn_womens_college_basketball_shots`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_shots) | 2026-12-31 |
| [`python/espn_wbb_07_rosters_creation.py`](python/espn_wbb_07_rosters_creation.py) | [`rosters`](docs/datasets/rosters.md) | [`espn_womens_college_basketball_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rosters) | 2026-12-31 |
| [`python/espn_wbb_08_player_season_stats_creation.py`](python/espn_wbb_08_player_season_stats_creation.py) | [`player_season_stats`](docs/datasets/player_season_stats.md) | [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) | 2026-12-31 |
| [`python/espn_wbb_09_team_season_stats_creation.py`](python/espn_wbb_09_team_season_stats_creation.py) | [`team_season_stats`](docs/datasets/team_season_stats.md) | [`espn_womens_college_basketball_team_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_season_stats) | 2026-12-31 |
| [`python/espn_wbb_10_standings_creation.py`](python/espn_wbb_10_standings_creation.py) | [`standings`](docs/datasets/standings.md) | [`espn_womens_college_basketball_standings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_standings) | 2026-12-31 |
| [`python/espn_wbb_11_game_rosters_creation.py`](python/espn_wbb_11_game_rosters_creation.py) | [`game_rosters`](docs/datasets/game_rosters.md) | [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) | 2026-12-31 |
| [`python/espn_wbb_12_officials_creation.py`](python/espn_wbb_12_officials_creation.py) | [`officials`](docs/datasets/officials.md) | [`espn_womens_college_basketball_officials`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_officials) | 2026-12-31 |
| [`python/espn_wbb_13_team_crosswalk_creation.py`](python/espn_wbb_13_team_crosswalk_creation.py) | [`team_crosswalk`](docs/datasets/team_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-31 |
| [`python/espn_wbb_14_schedule_crosswalk_creation.py`](python/espn_wbb_14_schedule_crosswalk_creation.py) | [`schedule_crosswalk`](docs/datasets/schedule_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-31 |
| [`python/espn_wbb_15_player_crosswalk_creation.py`](python/espn_wbb_15_player_crosswalk_creation.py) | [`player_crosswalk`](docs/datasets/player_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-31 |
| [`python/espn_wbb_16_rolling_windows_creation.py`](python/espn_wbb_16_rolling_windows_creation.py) | [`rolling_windows`](docs/datasets/rolling_windows.md) | [`espn_womens_college_basketball_rolling_windows`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rolling_windows) | 2026-12-31 |
| [`python/espn_wbb_17_metric_curves_creation.py`](python/espn_wbb_17_metric_curves_creation.py) | [`metric_curves`](docs/datasets/metric_curves.md) | [`ncaa_wbb_metric_curves`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/ncaa_wbb_metric_curves) | 2026-12-31 |
| [`python/espn_wbb_18_percentiles_creation.py`](python/espn_wbb_18_percentiles_creation.py) | [`percentiles`](docs/datasets/percentiles.md) | [`espn_womens_college_basketball_percentiles`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_percentiles) | 2026-12-31 |
<!-- END GENERATED: datasets -->

## **Usage**

### **Load the data**

In R:

```r
library(wehoop)

pbp <- load_wbb_pbp(seasons = 2027)
player_box <- load_wbb_player_box(seasons = 2025:2027)
```

In Python:

```python
from sportsdataverse.wbb import load_wbb_pbp

pbp = load_wbb_pbp(seasons=[2027])
```

### **Rebuild it**

| Command | What it does |
|---|---|
| `SDV_PUBLISH_DERIVED=1 bash scripts/daily_wbb_data_processor.sh -s 2027 -e 2027` | Builds every daily dataset for the season range, **publishes the releases** and commits the files |
| `bash scripts/daily_wbb_data_processor.sh -s 2027 -e 2027 -l derived` | Builds and publishes only the rolling windows, shooting curves and percentiles |
| `WBB_MODELS_ARGS="--seasons 2027 --dry-run" bash scripts/wbb_models.sh 01` | Builds the team ratings and prints the upload plan. Without `--dry-run` it publishes. Stages 02 (player value) and 04 (adjustment ledger) take the same options |

- **Without `SDV_PUBLISH_DERIVED=1`** the processor skips the rolling windows, shooting curves and percentiles. The scheduled run sets it.
- **Reprocess or recreate:** the processor rebuilds a season from the stored JSON in `wehoop-wbb-raw`. To fetch a game again, run the scraper there. Only the crosswalks read live sites (ESPN, Bart Torvik and Fox Sports).
- **Python builds the data.** `-l R` runs the older R stages as a fallback.
- **The ratings run on their own schedule**, daily at 13:00 UTC from November through April (`wbb_models_cron.yml`).

## **Repository layout**

<!-- BEGIN GENERATED: layout -->

```
wehoop-wbb-data/
├── R/   # R pipeline stages and publish toolchain
│   ├── espn_wbb_01_pbp_creation.R
│   ├── espn_wbb_02_team_box_creation.R
│   ├── espn_wbb_03_player_box_creation.R
│   ├── espn_wbb_04_player_core_creation.R
│   ├── espn_wbb_07_rosters_creation.R
│   ├── espn_wbb_08_player_season_stats_creation.R
│   ├── espn_wbb_09_team_season_stats_creation.R
│   ├── espn_wbb_10_standings_creation.R
│   ├── espn_wbb_11_game_rosters_creation.R
│   ├── espn_wbb_12_officials_creation.R
│   ├── manifest_upload_helper.R
│   ├── raw_download_helper.R
│   ├── wbb_13_team_crosswalk_creation.R
│   ├── wbb_14_schedule_crosswalk_creation.R
│   └── wbb_15_player_crosswalk_creation.R
├── docs/   # explainers, model reports and dataset docs
│   ├── datasets/
│   └── models/
├── logs/   # per-run logs (gitignored where large)
├── models/   # model artifacts, cards and the registry
├── ops/   # cron definitions and runbooks
│   ├── init/
│   ├── _r_no_publish.R
│   └── output_parity.sh
├── python/   # Python pipeline stages, numbered in build order
│   ├── wbb_data_build/
│   ├── wbb_model_publish/
│   ├── wehoop_wbb_data_build.egg-info/
│   ├── espn_wbb_00_all_creation.py
│   ├── espn_wbb_01_pbp_creation.py
│   ├── espn_wbb_02_team_box_creation.py
│   ├── espn_wbb_03_player_box_creation.py
│   ├── espn_wbb_04_player_core_creation.py
│   ├── espn_wbb_05_schedules_creation.py
│   ├── espn_wbb_06_shots_creation.py
│   ├── espn_wbb_07_rosters_creation.py
│   ├── espn_wbb_08_player_season_stats_creation.py
│   ├── espn_wbb_09_team_season_stats_creation.py
│   ├── espn_wbb_10_standings_creation.py
│   ├── espn_wbb_11_game_rosters_creation.py
│   ├── espn_wbb_12_officials_creation.py
│   └── … 7 more
├── scripts/   # bash drivers (the daily/weekly entry points)
│   ├── daily_wbb_data_processor.sh
│   └── wbb_models.sh
├── tests/   # test suite
│   ├── fixtures/
│   ├── wbb_data_build/
│   ├── __init__.py
│   ├── test_builder_scripts.py
│   ├── test_daily_processor_r_chain.py
│   ├── test_manifest_upsert.R
│   ├── test_model_manifest.py
│   ├── test_model_publish.py
│   ├── test_model_registry.py
│   ├── test_r_python_parity.py
│   └── test_raw_download_helper_r.py
└── wbb/
    ├── crosswalk/
    ├── game_rosters/
    ├── officials/
    ├── pbp/
    ├── player_box/
    ├── player_core/
    ├── player_season_stats/
    ├── rosters/
    └── … 5 more
```

<!-- END GENERATED: layout -->

## **Reports & explainers**

<!-- BEGIN GENERATED: reports -->

| Report | What it is | Last updated |
|---|---|---|
| [Model registry](models/REGISTRY.md) | model | artifact | gates | retrain, one row per published model | 2026-09-01 |
| [Model reports & cards](docs/models/) | 4 files, one per item | 2026-09-01 |
| [Dataset docs (column-level, generated)](docs/datasets/) | 18 files, one per item | 2026-08-24 |

<!-- END GENERATED: reports -->

## **Automation & status**

<!-- BEGIN GENERATED: status -->

| workflow | schedule | last run |
|---|---|---|
| [![daily_wbb.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/daily_wbb.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/daily_wbb.yml) | days 18-31 07:00 UTC in Oct; daily 07:00 UTC in Nov-Dec; daily 07:00 UTC in Jan-Mar; days 1-12 07:00 UTC in Apr | 2026-08-24 |
| [![orphan_scripts.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/orphan_scripts.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/orphan_scripts.yml) | on push / PR / dispatch | 2026-08-27 |
| [![tests.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/tests.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/tests.yml) | on push / PR / dispatch | 2026-08-27 |
| [![wbb_models_cron.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/wbb_models_cron.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/wbb_models_cron.yml) | daily 13:00 UTC in Nov-Dec; daily 13:00 UTC in Jan-Apr | never run |
| [![weekly_output_parity.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/weekly_output_parity.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/weekly_output_parity.yml) | Mondays 12:00 UTC | 2026-08-31 |
| [![weekly_wbb.yml](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/weekly_wbb.yml/badge.svg)](https://github.com/sportsdataverse/wehoop-wbb-data/actions/workflows/weekly_wbb.yml) | Sundays 06:00 UTC | 2026-08-30 |

| release tag | assets | size | last publish |
|---|---:|---:|---|
| [`espn_womens_college_basketball_schedules`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules) | 85 | 408.2 MB | 2026-07-17 |
| [`espn_womens_college_basketball_pbp`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp) | 73 | 8,532.8 MB | 2026-08-24 |
| [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) | 72 | 77.5 MB | 2026-08-24 |
| [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) | 72 | 956.8 MB | 2026-08-24 |
| [`espn_womens_college_basketball_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rosters) | 11 | 8.2 MB | 2026-08-30 |
| [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) | 71 | 541.4 MB | 2026-08-24 |
| [`espn_womens_college_basketball_player_core`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_core) | 66 | 39.7 MB | 2026-08-24 |
| [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) | 61 | 95.2 MB | 2026-08-24 |
| [`espn_womens_college_basketball_team_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_season_stats) | 49 | 56.7 MB | 2026-08-24 |
| [`espn_womens_college_basketball_standings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_standings) | 68 | 139.6 MB | 2026-08-24 |
| [`espn_womens_college_basketball_officials`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_officials) | 37 | 10.4 MB | 2026-08-24 |
| [`espn_womens_college_basketball_shots`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_shots) | 74 | 1,019.4 MB | 2026-08-24 |
| [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 79 | 12.2 MB | 2026-07-17 |

<!-- END GENERATED: status -->

## **Consumers**

The packages that read what this repo produces:

- **R:** [wehoop](https://wehoop.sportsdataverse.org): docs at <https://wehoop.sportsdataverse.org>
- **Python:** [`sportsdataverse.wbb`](https://github.com/sportsdataverse/sportsdataverse-py): docs at <https://py.sportsdataverse.org>

Related repositories:

- [wehoop-wbb-raw repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wbb-raw)
- [wehoop-wnba-raw repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wnba-raw)
- [wehoop-wnba-data repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wnba-data)
- [wehoop-wnba-stats-raw repository (source: WNBA Stats)](https://github.com/sportsdataverse/wehoop-wnba-stats-raw)
- [wehoop-wnba-stats-data repository (source: WNBA Stats)](https://github.com/sportsdataverse/wehoop-wnba-stats-data)
- [ncaa-wbb-hoops-raw repository (source: stats.ncaa.org)](https://github.com/sportsdataverse/ncaa-wbb-hoops-raw)
- [ncaa-wbb-hoops-data repository (source: stats.ncaa.org)](https://github.com/sportsdataverse/ncaa-wbb-hoops-data)
- [hoopR-mbb-data repository (sibling league: men's college basketball, source: ESPN)](https://github.com/sportsdataverse/hoopR-mbb-data)

## **Stage inventory**

Every numbered pipeline stage in `python/` (auto-listed; run subsets with the `scripts/*.sh` drivers by number or name):

- `python/espn_wbb_00_all_creation.py`
- `python/espn_wbb_01_pbp_creation.py`
- `python/espn_wbb_02_team_box_creation.py`
- `python/espn_wbb_03_player_box_creation.py`
- `python/espn_wbb_04_player_core_creation.py`
- `python/espn_wbb_05_schedules_creation.py`
- `python/espn_wbb_06_shots_creation.py`
- `python/espn_wbb_07_rosters_creation.py`
- `python/espn_wbb_08_player_season_stats_creation.py`
- `python/espn_wbb_09_team_season_stats_creation.py`
- `python/espn_wbb_10_standings_creation.py`
- `python/espn_wbb_11_game_rosters_creation.py`
- `python/espn_wbb_12_officials_creation.py`
- `python/espn_wbb_13_team_crosswalk_creation.py`
- `python/espn_wbb_14_schedule_crosswalk_creation.py`
- `python/espn_wbb_15_player_crosswalk_creation.py`
- `python/espn_wbb_99_schedule_master_creation.py`
- `python/wbb_model_01_ratings.py`
- `python/wbb_model_02_player_value.py`
- `python/wbb_model_03_wp_enrich.py`
- `python/wbb_model_04_adjustment_ledger.py`

Model release tags published from here: `espn_womens_college_basketball_pbp`, `wbb_player_value`, `wbb_ratings`, `wbb_team_adjustment_ledger`

## **Maintainer setup**

- **Python 3 with [uv](https://docs.astral.sh/uv/).** These are the checks `tests.yml` runs:

  ```sh
  uv sync --frozen --dev
  uv run pytest -q -m "not archive"
  uv run ruff check python tests
  uv run python -m wbb_data_build.docs --check --no-live
  ```

- **Secrets (names only):** `SDV_GH_TOKEN` uploads to `sportsdataverse-data`; the built-in `GITHUB_TOKEN` commits to this repository.
- **The tests also need R** with the `jsonlite`, `purrr`, `tibble`, `glue` and `rlang` packages.
- **The dataset inventory above is generated** by `python -m wbb_data_build.docs`. Don't edit it by hand.
- Contributions are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has the commit and pull request rules; run the checks above instead of its R package steps.

## **The SportsDataverse**

`wehoop-wbb-data` is part of the [SportsDataverse](https://sportsdataverse.org/), a set of
open-source packages for sports data. It builds the women's college basketball data that `wehoop` and the Python package load.

| Package | Sport / Scope |
|---|---|
| [**cfbfastR**](https://cfbfastR.sportsdataverse.org/) | College football |
| [**hoopR**](https://hoopR.sportsdataverse.org/) | Men's basketball (NBA and NCAA) |
| [**wehoop**](https://wehoop.sportsdataverse.org/) | Women's basketball (WNBA and NCAA) |
| [**fastRhockey**](https://fastRhockey.sportsdataverse.org/) | Hockey (NHL and PWHL) |
| [**baseballr**](https://billpetti.github.io/baseballr/) | Baseball (MLB, MiLB, NCAA) |
| [**softballR**](https://github.com/sportsdataverse/softballR) | College softball |
| [**oddsapiR**](https://oddsapiR.sportsdataverse.org/) | Sports betting odds |
| [**recruitR**](https://recruitR.sportsdataverse.org/) | College football recruiting |
| [**usfootballR**](https://usfootballR.sportsdataverse.org/) | US soccer |
| [**cfbseedR**](https://cfbseedR.sportsdataverse.org/) · [**cfb4th**](https://cfb4th.sportsdataverse.org/) | CFB playoff simulation · fourth-down decisions |
| [**cfbplotR**](https://cfbplotR.sportsdataverse.org/) · [**sdvplotR**](https://sdvplotR.sportsdataverse.org/) · [**sportyR**](https://sportyR.sportsdataverse.org/) | Logos, colors, tables · playing surfaces |
| [**sportsdataverse-R**](https://r.sportsdataverse.org/) | Umbrella R metapackage |
| [**sportsdataverse-py**](https://py.sportsdataverse.org/) · [**sportsdataverse.js**](https://js.sportsdataverse.org/) | Python and Node.js |

See the full ecosystem at [sportsdataverse.org](https://sportsdataverse.org/).

## **Follow [wehoop](https://x.com/wehoop) and the [SportsDataverse](https://x.com/SportsDataverse) on X and star this repo**

[![X Follow](https://img.shields.io/twitter/follow/wehoop?color=blue&label=%40wehoop&logo=x&style=for-the-badge)](https://x.com/wehoop)
[![X Follow](https://img.shields.io/twitter/follow/SportsDataverse?color=blue&label=%40SportsDataverse&logo=x&style=for-the-badge)](https://x.com/SportsDataverse)

[![GitHub stars](https://img.shields.io/github/stars/sportsdataverse/wehoop-wbb-data.svg?color=eee&logo=github&style=for-the-badge&label=Star%20wehoop--wbb--data&maxAge=2592000)](https://github.com/sportsdataverse/wehoop-wbb-data)

## **Our Authors**

- [Saiem Gilani](https://x.com/saiemgilani)
  <a href="https://x.com/saiemgilani" target="blank"><img src="https://img.shields.io/twitter/follow/saiemgilani?color=blue&label=%40saiemgilani&logo=x&style=for-the-badge" alt="@saiemgilani" /></a>
  <a href="https://github.com/saiemgilani" target="blank"><img src="https://img.shields.io/github/followers/saiemgilani?color=eee&logo=Github&style=for-the-badge" alt="@saiemgilani" /></a>

- [Geoffery Hutchinson](https://x.com/hutchngo)
  <a href="https://x.com/hutchngo" target="blank"><img src="https://img.shields.io/twitter/follow/hutchngo?color=blue&label=%40hutchngo&logo=x&style=for-the-badge" alt="@hutchngo" /></a>
  <a href="https://github.com/hutchngo" target="blank"><img src="https://img.shields.io/github/followers/hutchngo?color=eee&logo=Github&style=for-the-badge" alt="@hutchngo" /></a>

## **Code of Conduct**

This project has a [Code of Conduct](CODE_OF_CONDUCT.md). By contributing, you agree to follow it.

## **Citations**

To cite this data in publications, please use:

```bibtex
@misc{wehoop_wbb_data,
  author = {Gilani, Saiem and Hutchinson, Geoffery},
  title = {wehoop-wbb-data: ESPN women's college basketball data for the SportsDataverse},
  url = {https://github.com/sportsdataverse/wehoop-wbb-data},
  year = {2023}
}
```

## **License**

The data in this repository and its releases is licensed under the [Creative Commons Attribution 4.0 International license (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/); see [LICENSE](LICENSE). You may share and adapt SportsDataverse's part of it for any purpose, including commercially, as long as you give credit. Suggested credit: "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0."

The license covers SportsDataverse's rights in the data: how it was collected, cleaned, joined and modeled. It doesn't grant rights a source holds itself, such as league or team names and logos or a provider's own terms, and it doesn't cover betting lines or odds that appear in the data.

How this applies to private research, commercial use and upstream providers' terms: see [DATA-USE.md](https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md).
