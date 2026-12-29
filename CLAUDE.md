# CLAUDE.md — wehoop-wbb-data

R compiler (`DESCRIPTION` package `wehoop.wbb`, not on CRAN) that reshapes
per-game ESPN women's college basketball JSON from the paired
[wehoop-wbb-raw](https://github.com/sportsdataverse/wehoop-wbb-raw) into
season-level parquet/csv/rds, then uploads them as GitHub Releases on
`sportsdataverse/sportsdataverse-data`. The `wehoop` package's `load_wbb_*()`
loaders read those releases via piggyback URLs.

Pipeline: `ESPN -> wehoop-wbb-raw --push--> wehoop-wbb-data [HERE] --release--> sportsdataverse-data --> wehoop`.

## Commands (verified)

Driven by `scripts/daily_wbb_data_processor.sh` (getopts `-s -e -l`; Python
`wbb_data_build` builds + publishes the 12 raw-derived datasets, then R runs
the crosswalks and Python the schedule master + run summary; commits + pushes).
Reads raw JSON from `raw.githubusercontent.com/sportsdataverse/wehoop-wbb-raw`
over HTTP (the 58GB raw repo is never cloned), caching under `.wbb_raw_cache/`.

```sh
bash scripts/daily_wbb_data_processor.sh -s 2025 -e 2025       # full daily compile (CI entry point)
bash scripts/daily_wbb_data_processor.sh -s 2025 -e 2025 -l R  # full-R fallback path (manual only)
bash scripts/daily_wbb_data_processor.sh -s 2004 -e 2026 -l derived  # build + PUBLISH only the three derived datasets
Rscript R/espn_wbb_01_pbp_creation.R -s 2025 -e 2025           # any single R creation script
```

Creation scripts run in dataset order 01-12 (see the Datasets table); the R
fallback keeps `espn_wbb_01`-`03` + `07`-`12` (no R counterpart for
player_core/schedules/shots). The crosswalks `wbb_13_team_crosswalk`,
`wbb_14_schedule_crosswalk` and `wbb_15_player_crosswalk` are Python in the
default path; their R scripts stay as the `-l R` rollback.

A failed download never drops a game silently: the R stages read the raw repo only through `R/raw_download_helper.R`
(the same file in hoopR-mbb-data, hoopR-nba-data, wehoop-wbb-data and wehoop-wnba-data: change all four), which retries a
429, a 5xx, a rate-limit 403 or a broken transfer like the Python build does. A file that still cannot be downloaded stops
that season's dataset before it is built, names the ids and ends the script with an error. For 01 to 03 a listed game with
no file (404), or one that is not JSON, does the same. A game that downloads and cannot be parsed is left out and named in
the log. When 01 or 02 fails, `-l R` skips the later ones of 01 to 03, which read its schedule, and puts back that season's
earlier schedule. `wp_enrich` is skipped as well. The weekly roster refresh runs `espn_wbb_07` the same way: it fails instead
of publishing a roster with teams missing. A GitHub contents listing ends at 1,000 files without saying so: list a bigger
folder, like the season stats of about 8,700 players in `espn_wbb_08`, through the git trees address.

Three **derived** datasets (16-18) come last, from sportsdataverse-py's
`analytics` functions: `rolling_windows` (each shooter's last 50 / 200 attempts,
from the tree's shots of every season since 2004 + schedules), `metric_curves`
(FG% by shot distance, from the `ncaa_wbb_shots` release, 2019 on) and
`percentiles` (99-rung ladders of team-game rates, from team_box + schedules).
The daily workflow builds and publishes them, unless the repo variable
`SDV_PUBLISH_DERIVED` is `0`; one whose inputs were not rebuilt that run is skipped.
A local run needs `SDV_PUBLISH_DERIVED=1`, and `-l R` never builds them; a failure there warns and never fails the run. A
backfill is `-l derived`, or the workflow's `derived_only` input.
Their ids are text. `id_source` names the player ids: "espn" on rolling_windows,
"ncaa" (a new player id every season) on metric_curves, where team ids are still ESPN's.

One-time bootstraps (run from the repo root):
`ops/init/0000_create_wehoop_releases_init.R` (creates release tags idempotently),
`ops/init/0001_push_existing_release_data.R`. `wbb_data_build.summary` writes
the CI run summary.

`GITHUB_PAT` is required for uploads (CI injects `secrets.SDV_GH_TOKEN`).

The **Python producer** (`python/wbb_data_build/`, uv + polars, parity-tested
against the released parquets) owns the 12 raw-derived datasets in the daily
cron and writes `.rds` natively (wehoop's `load_wbb_*` reads rds) — see
`python/wbb_data_build/README.md`. R is retained only for the three
crosswalk datasets (live ESPN+Torvik+Fox inputs).

```sh
cd python && uv run pytest        # offline parity + smoke suite
uv run python -m wbb_data_build --dataset team_box -s 2025 -e 2025 --dry-run
```

## Outputs

Local committed output under `wbb/<dataset>/{rds,csv,parquet}/`; each script
also uploads to its release tag on `sportsdataverse-data`:

| Release tag | Loader |
|---|---|
| `espn_womens_college_basketball_schedules` | `wehoop::load_wbb_schedule()` |
| `espn_womens_college_basketball_pbp` | `load_wbb_pbp()` |
| `espn_womens_college_basketball_team_boxscores` | `load_wbb_team_box()` |
| `espn_womens_college_basketball_player_boxscores` | `load_wbb_player_box()` |

…plus rosters / player_season_stats / team_season_stats / standings /
game_rosters / officials / shots / crosswalk / rolling_windows /
metric_curves (`ncaa_wbb_metric_curves`) / percentiles tags (one per creation script).

## CI

- `.github/workflows/daily_wbb.yml` — cron (in-season, `0 7 UTC`) +
  `repository_dispatch` type `daily_wbb_data` (fired by the raw repo) +
  `workflow_dispatch`; Windows runner. Extracts years from the dispatch commit
  message (`Start:`/`End:` regex), defaulting to `wehoop::most_recent_wbb_season()`.
- `.github/workflows/weekly_wbb.yml` — Sunday `0 6 UTC` roster refresh (runs `espn_wbb_07_rosters_creation.R`).
- `.github/workflows/complete_season_lines.yml`: by hand, dry run by default. Completes past `player_season_stats` files from
  the box scores (`season_lines.py`) and republishes them, from the committed files; a season with `stat_source` is skipped.
- `.github/workflows/pbp_rescore.yml`: by hand, dry run by default. Scores published play-by-play seasons again
  (`wbb_model_03_wp_enrich.py --from-release`), no rebuild from raw, after a win probability change in sportsdataverse-py has
  been pinned. It reads the plays, schedule and team box from the release, since a correction uploaded there may not be in the
  tree, and refuses a season where anything but `RESCORED_COLS` would change. `pregame_home_prob` is sportsdataverse-py's
  prior-blended projection, which reads last season from the release; seasons through 2008 keep the weekly ratings.

### Publish guard (`python/wbb_data_build/publish_guard.py`)

Before any upload, `publish_dataset` downloads the published parquet and refuses (`PublishGuardError`; the
release keeps its file, the dataset is marked failed) when the new one lost data: rows or distinct ids down
more than 1% (roster rows 20%), a published column gone or now all null, a key id newly null on over 5% of
rows, more than 1% (and more than five) of the schedule's finals missing from a box score file, or under 95%
of the players with minutes in the season stats. A failed download also refuses. The module docstring has
the evidence for each number.

- **The loss is intended:** run `daily_wbb.yml` by hand with `skip_publish_guard` ticked, or set
  `SDV_SKIP_PUBLISH_GUARD=1` for a local or droplet run. The findings are then logged instead.
- **A refused file doesn't stay in the tree**: the season's files and its manifest row go back to the last
  commit, so later steps and the commit use the last good version. The log names the temporary directory
  that holds the refused files.
- The R rollback path (`-l R`), except its pbp (`wp_enrich` publishes that), and the R roster refresh don't go
  through it.
- The module, its test and its fixtures are the same in hoopR-mbb-data, hoopR-nba-data, wehoop-wbb-data and
  wehoop-wnba-data: change all four together.

## Model registry

Model datasets are built by `python/wbb_model_publish` (thin orchestration over
sdv-py's `sportsdataverse.wbb` compute surface; both compute fns load the
released ESPN inputs themselves, so no local data tree) and published to
`sportsdataverse-data` by `.github/workflows/wbb_models_cron.yml` — daily
in-season cron (Nov–Apr, `0 13 UTC`) + `workflow_dispatch` (`seasons` range,
`dry_run` plan-only input). Rows are mandatory for new published
models/artifacts; "frozen" is a valid cadence but must be explicit.

| model | artifact(s) | release tag | training data (seasons/source) | fitting script | gates at publish | last retrain | cadence |
|---|---|---|---|---|---|---|---|
| `wbb_ratings` (opponent-adjusted AdjO/AdjD/AdjEM/AdjTempo per team-season) | `wbb_ratings_{season}.parquet` + `wbb_ratings_card.json` | [`wbb_ratings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_ratings) | 2009+ (wehoop end-year; ESPN files 2009–2012 team turnovers under `team_turnovers`, read since sdv-py #622 — the floor was 2013 from 2026-09-02 to 2026-09-30 while the engine missed that key; 2008 and earlier have no turnovers under any key, and the 2008 asset was withdrawn 2026-09-29); released ESPN WBB schedules + team boxscores via sdv-py `wbb_team_ratings()`; 2011–2016 add the Division I games of `ncaa_wbb_team_box`, and 2009–2010 come from final scores alone (net rating only, the offense, defense and tempo columns are null) | `python/wbb_model_publish/builders.py` (`build_ratings`) | season floor 2009 (`MIN_SEASON_RATINGS`) + sdv-py's zero-turnover guard (a game at 0 turnovers is dropped; >10% of a season's games refuses it) + refuse-empty 0-row publish; adjustment fixed point/constants oracle-gated in sdv-py's T1.1 suite | recomputed each publish; 2008–2026 backfill published 2026-07-17; 2009–2018 republished 2026-09-30 (turnover key fix; 2018 shell-game fix); 2009–2016 republished 2026-12-23 (full schedules) | daily in-season cron |
| `wbb_player_value` (team-constrained box Plus/Minus per player-season) | `wbb_player_value_{season}.parquet` + `wbb_player_value_card.json` | [`wbb_player_value`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_player_value) | 2014+ (full-coverage seasons only); released ESPN WBB player boxscores via sdv-py `wbb_box_bpm()`; coefficients = the team-constrained artifact bundled in sdv-py | `python/wbb_model_publish/builders.py` (`build_player_value`); coefficient fit lives in sdv-py (T1.2) | season floor 2014 (`MIN_SEASON_PLAYER_VALUE`) + refuse-empty 0-row publish; coefficients oracle-gated in sdv-py's T1.2 suite | dataset recomputed each publish; 2014–2026 backfill published 2026-07-17; bundled coefficient retrain date TODO (tracked in sdv-py) | daily in-season cron |
| `wbb_team_adjustment_ledger` (each game's share of a team's season AdjEM, one row per team per game) | `wbb_team_adjustment_ledger_{season}.parquet` + `wbb_team_adjustment_ledger_card.json` | [`wbb_team_adjustment_ledger`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_team_adjustment_ledger) | 2017+ (ESPN has a team box for only 13% to 33% of 2009-2016 games); released ESPN WBB schedules + team boxscores via sdv-py `wbb_adjustment_ledger()` | `python/wbb_model_publish/builders.py` (`build_adjustment_ledger`) | season floor 2017 (`MIN_SEASON_LEDGER`) + `assert_ledger_adds_up`: two rows per game, finite ratings, a name on every row, at least 300 teams, shares within 1e-6 of `adj_em`; a season too young to rate before Dec 1 is skipped | recomputed each publish (no fit) | daily in-season cron |

## Gotchas

- Daily CI commit subject `"WBB Data update (Start: <yr> End: <yr>)"` is load-bearing — don't restyle.
- Schedules + shots are emitted inside `espn_wbb_01_pbp_creation.R`; don't add a separate schedule/shots script — extend `01`.
- Release tags are load-bearing for `wehoop::load_wbb_*()` URL builders; renaming a tag or reorganizing `wbb/` is a breaking change.
- `DESCRIPTION` `Remotes:` pins `wehoop` + `sportsdataverse-data` + `piggyback`; license is CC BY 4.0 (data-repo convention), not MIT.
- Never add AI co-author trailers to commits. Use Conventional Commits (`feat(compile):`, `fix(pbp):`, `ci:`).

## Datasets

<!-- BEGIN GENERATED: datasets -->
| Script | Dataset | Release tag | Last published |
|---|---|---|---|
| [`python/espn_wbb_01_pbp_creation.py`](python/espn_wbb_01_pbp_creation.py) | [`pbp`](docs/datasets/pbp.md) | [`espn_womens_college_basketball_pbp`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_pbp) | 2026-12-29 |
| [`python/espn_wbb_02_team_box_creation.py`](python/espn_wbb_02_team_box_creation.py) | [`team_box`](docs/datasets/team_box.md) | [`espn_womens_college_basketball_team_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_boxscores) | 2026-12-29 |
| [`python/espn_wbb_03_player_box_creation.py`](python/espn_wbb_03_player_box_creation.py) | [`player_box`](docs/datasets/player_box.md) | [`espn_womens_college_basketball_player_boxscores`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_boxscores) | 2026-12-29 |
| [`python/espn_wbb_04_player_core_creation.py`](python/espn_wbb_04_player_core_creation.py) | [`player_core`](docs/datasets/player_core.md) | [`espn_womens_college_basketball_player_core`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_core) | 2026-12-29 |
| [`python/espn_wbb_05_schedules_creation.py`](python/espn_wbb_05_schedules_creation.py) | [`schedules`](docs/datasets/schedules.md) | [`espn_womens_college_basketball_schedules`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_schedules) | 2026-12-29 |
| [`python/espn_wbb_06_shots_creation.py`](python/espn_wbb_06_shots_creation.py) | [`shots`](docs/datasets/shots.md) | [`espn_womens_college_basketball_shots`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_shots) | 2026-12-29 |
| [`python/espn_wbb_07_rosters_creation.py`](python/espn_wbb_07_rosters_creation.py) | [`rosters`](docs/datasets/rosters.md) | [`espn_womens_college_basketball_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rosters) | 2026-12-29 |
| [`python/espn_wbb_08_player_season_stats_creation.py`](python/espn_wbb_08_player_season_stats_creation.py) | [`player_season_stats`](docs/datasets/player_season_stats.md) | [`espn_womens_college_basketball_player_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_player_season_stats) | 2026-12-29 |
| [`python/espn_wbb_09_team_season_stats_creation.py`](python/espn_wbb_09_team_season_stats_creation.py) | [`team_season_stats`](docs/datasets/team_season_stats.md) | [`espn_womens_college_basketball_team_season_stats`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_team_season_stats) | 2026-12-29 |
| [`python/espn_wbb_10_standings_creation.py`](python/espn_wbb_10_standings_creation.py) | [`standings`](docs/datasets/standings.md) | [`espn_womens_college_basketball_standings`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_standings) | 2026-12-29 |
| [`python/espn_wbb_11_game_rosters_creation.py`](python/espn_wbb_11_game_rosters_creation.py) | [`game_rosters`](docs/datasets/game_rosters.md) | [`espn_womens_college_basketball_game_rosters`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_game_rosters) | 2026-12-29 |
| [`python/espn_wbb_12_officials_creation.py`](python/espn_wbb_12_officials_creation.py) | [`officials`](docs/datasets/officials.md) | [`espn_womens_college_basketball_officials`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_officials) | 2026-12-29 |
| [`python/espn_wbb_13_team_crosswalk_creation.py`](python/espn_wbb_13_team_crosswalk_creation.py) | [`team_crosswalk`](docs/datasets/team_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-29 |
| [`python/espn_wbb_14_schedule_crosswalk_creation.py`](python/espn_wbb_14_schedule_crosswalk_creation.py) | [`schedule_crosswalk`](docs/datasets/schedule_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-29 |
| [`python/espn_wbb_15_player_crosswalk_creation.py`](python/espn_wbb_15_player_crosswalk_creation.py) | [`player_crosswalk`](docs/datasets/player_crosswalk.md) | [`wbb_crosswalk`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/wbb_crosswalk) | 2026-12-29 |
| [`python/espn_wbb_16_rolling_windows_creation.py`](python/espn_wbb_16_rolling_windows_creation.py) | [`rolling_windows`](docs/datasets/rolling_windows.md) | [`espn_womens_college_basketball_rolling_windows`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_rolling_windows) | 2026-12-29 |
| [`python/espn_wbb_17_metric_curves_creation.py`](python/espn_wbb_17_metric_curves_creation.py) | [`metric_curves`](docs/datasets/metric_curves.md) | [`ncaa_wbb_metric_curves`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/ncaa_wbb_metric_curves) | 2026-12-29 |
| [`python/espn_wbb_18_percentiles_creation.py`](python/espn_wbb_18_percentiles_creation.py) | [`percentiles`](docs/datasets/percentiles.md) | [`espn_womens_college_basketball_percentiles`](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_womens_college_basketball_percentiles) | 2026-12-29 |
<!-- END GENERATED: datasets -->

## Alt-source crosswalk fill (droplet cron)

`bash scripts/cron_alt_fill.sh -s YYYY [-e YYYY] [-n]` runs on the droplet, not in a workflow:
`/mnt/sdv_repos/bin/alt_daily.sh` (12:45 ET) calls it after parsing the season's CBS / Fox / Yahoo
box scores into `wehoop-wbb-alt-data`. It fills Fox / Yahoo ids into the committed WBB schedule + player crosswalks from the parsed box-score history (`python -m wbb_data_build.alt_fill`; Yahoo's only roster endpoint is today's roster, so `yahoo_player_id` can come from nowhere else), commits and publishes only when ids changed. `-n` is a dry run into a temp tree; no commit, no publish.
