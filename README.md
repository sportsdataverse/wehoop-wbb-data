# wehoop-wbb-data

## wehoop ESPN WBB workflow diagram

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

[wehoop-wbb-raw repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wbb-raw)

[wehoop-wbb-data repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wbb-data)

[wehoop-wnba-raw repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wnba-raw)

[wehoop-wnba-data repository (source: ESPN)](https://github.com/sportsdataverse/wehoop-wnba-data)

[wehoop-wnba-stats-raw repository (source: WNBA Stats)](https://github.com/sportsdataverse/wehoop-wnba-stats-raw)

[wehoop-wnba-stats-data repository (source: WNBA Stats)](https://github.com/sportsdataverse/wehoop-wnba-stats-data)

[ncaa-wbb-hoops-raw repository (source: stats.ncaa.org)](https://github.com/sportsdataverse/ncaa-wbb-hoops-raw)

[ncaa-wbb-hoops-data repository (source: stats.ncaa.org)](https://github.com/sportsdataverse/ncaa-wbb-hoops-data)

[hoopR-mbb-data repository (sibling league: men's college basketball, source: ESPN)](https://github.com/sportsdataverse/hoopR-mbb-data)

## Women's Basketball Data Releases

[ESPN Women's College Basketball Schedules](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules)

[ESPN Women's College Basketball PBP](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp)

[ESPN Women's College Basketball Team Boxscores](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores)

[ESPN Women's College Basketball Player Boxscores](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores)

[ESPN WNBA Schedules](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_wnba_schedules)

[ESPN WNBA PBP](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_wnba_pbp)

[ESPN WNBA Team Boxscores](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_wnba_team_boxscores)

[ESPN WNBA Player Boxscores](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_wnba_player_boxscores)


## Repository layout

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
│   ├── test_manifest_upsert.R
│   ├── test_model_manifest.py
│   ├── test_model_publish.py
│   ├── test_model_registry.py
│   └── test_r_python_parity.py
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

## Datasets

<!-- BEGIN GENERATED: datasets -->
| Script | Dataset | Release tag | Last published |
|---|---|---|---|
| [`python/espn_wbb_01_pbp_creation.py`](python/espn_wbb_01_pbp_creation.py) | [`pbp`](docs/datasets/pbp.md) | [`espn_womens_college_basketball_pbp`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp) | 2026-12-23 |
| [`python/espn_wbb_02_team_box_creation.py`](python/espn_wbb_02_team_box_creation.py) | [`team_box`](docs/datasets/team_box.md) | [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) | 2026-12-23 |
| [`python/espn_wbb_03_player_box_creation.py`](python/espn_wbb_03_player_box_creation.py) | [`player_box`](docs/datasets/player_box.md) | [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) | 2026-12-23 |
| [`python/espn_wbb_04_player_core_creation.py`](python/espn_wbb_04_player_core_creation.py) | [`player_core`](docs/datasets/player_core.md) | [`espn_womens_college_basketball_player_core`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_core) | 2026-12-23 |
| [`python/espn_wbb_05_schedules_creation.py`](python/espn_wbb_05_schedules_creation.py) | [`schedules`](docs/datasets/schedules.md) | [`espn_womens_college_basketball_schedules`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules) | 2026-12-23 |
| [`python/espn_wbb_06_shots_creation.py`](python/espn_wbb_06_shots_creation.py) | [`shots`](docs/datasets/shots.md) | [`espn_womens_college_basketball_shots`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_shots) | 2026-12-23 |
| [`python/espn_wbb_07_rosters_creation.py`](python/espn_wbb_07_rosters_creation.py) | [`rosters`](docs/datasets/rosters.md) | [`espn_womens_college_basketball_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rosters) | 2026-12-24 |
| [`python/espn_wbb_08_player_season_stats_creation.py`](python/espn_wbb_08_player_season_stats_creation.py) | [`player_season_stats`](docs/datasets/player_season_stats.md) | [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) | 2026-12-23 |
| [`python/espn_wbb_09_team_season_stats_creation.py`](python/espn_wbb_09_team_season_stats_creation.py) | [`team_season_stats`](docs/datasets/team_season_stats.md) | [`espn_womens_college_basketball_team_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_season_stats) | 2026-12-24 |
| [`python/espn_wbb_10_standings_creation.py`](python/espn_wbb_10_standings_creation.py) | [`standings`](docs/datasets/standings.md) | [`espn_womens_college_basketball_standings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_standings) | 2026-12-24 |
| [`python/espn_wbb_11_game_rosters_creation.py`](python/espn_wbb_11_game_rosters_creation.py) | [`game_rosters`](docs/datasets/game_rosters.md) | [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) | 2026-12-24 |
| [`python/espn_wbb_12_officials_creation.py`](python/espn_wbb_12_officials_creation.py) | [`officials`](docs/datasets/officials.md) | [`espn_womens_college_basketball_officials`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_officials) | 2026-12-24 |
| [`python/espn_wbb_13_team_crosswalk_creation.py`](python/espn_wbb_13_team_crosswalk_creation.py) | [`team_crosswalk`](docs/datasets/team_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-24 |
| [`python/espn_wbb_14_schedule_crosswalk_creation.py`](python/espn_wbb_14_schedule_crosswalk_creation.py) | [`schedule_crosswalk`](docs/datasets/schedule_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-24 |
| [`python/espn_wbb_15_player_crosswalk_creation.py`](python/espn_wbb_15_player_crosswalk_creation.py) | [`player_crosswalk`](docs/datasets/player_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-24 |
| [`python/espn_wbb_16_rolling_windows_creation.py`](python/espn_wbb_16_rolling_windows_creation.py) | [`rolling_windows`](docs/datasets/rolling_windows.md) | [`espn_womens_college_basketball_rolling_windows`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rolling_windows) | 2026-12-23 |
| [`python/espn_wbb_17_metric_curves_creation.py`](python/espn_wbb_17_metric_curves_creation.py) | [`metric_curves`](docs/datasets/metric_curves.md) | [`ncaa_wbb_metric_curves`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/ncaa_wbb_metric_curves) | 2026-12-24 |
| [`python/espn_wbb_18_percentiles_creation.py`](python/espn_wbb_18_percentiles_creation.py) | [`percentiles`](docs/datasets/percentiles.md) | [`espn_womens_college_basketball_percentiles`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_percentiles) | 2026-12-23 |
<!-- END GENERATED: datasets -->

## Reports & explainers

<!-- BEGIN GENERATED: reports -->

| Report | What it is | Last updated |
|---|---|---|
| [Model registry](models/REGISTRY.md) | model | artifact | gates | retrain, one row per published model | 2026-09-01 |
| [Model reports & cards](docs/models/) | 4 files, one per item | 2026-09-01 |
| [Dataset docs (column-level, generated)](docs/datasets/) | 18 files, one per item | 2026-08-24 |

<!-- END GENERATED: reports -->

## Automation & status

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

## Consumers

The packages that read what this repo produces:

- **R:** [wehoop](https://wehoop.sportsdataverse.org) — docs at <https://wehoop.sportsdataverse.org>
- **Python:** [`sportsdataverse.wbb`](https://github.com/sportsdataverse/sportsdataverse-py) — docs at <https://py.sportsdataverse.org>

## Stage inventory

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

## License

The data in this repository and its releases is licensed under the [Creative Commons Attribution 4.0 International license (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/); see [LICENSE](LICENSE). You may share and adapt SportsDataverse's part of it for any purpose, including commercially, as long as you give credit. Suggested credit: "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0."

The license covers SportsDataverse's rights in the data: how it was collected, cleaned, joined and modeled. It doesn't grant rights a source holds itself, such as league or team names and logos or a provider's own terms, and it doesn't cover betting lines or odds that appear in the data.

How this applies to private research, commercial use and upstream providers' terms: see [DATA-USE.md](https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md).
