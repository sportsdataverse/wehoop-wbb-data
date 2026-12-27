#!/bin/bash
# Compile wehoop-wbb-data datasets, per season (Python-first cutover).
#
# The 11 raw-derived datasets are built by `wbb_data_build` (parity-validated
# port of espn_wbb_01..09). Build order matters: shots project the built pbp
# parquet; schedules stamp flags from the built pbp/team_box/player_box
# parquets. The team + schedule crosswalks (wbb_13-14) are Python; the player
# crosswalk (wbb_15) stays on R (live ESPN+Fox rosters),
# and R also serializes every Python parquet to .rds (wehoop's load_* reads
#
# Usage: bash scripts/daily_wbb_data_processor.sh -s 2026 -e 2026
set -uo pipefail

# -l derived builds and publishes ONLY rolling_windows, metric_curves and percentiles for
# the season range, from the committed tree.
#
# -l selects the language for the 12 raw-derived datasets. Python is the
# production default; `-l R` is the rollback path that used to live in a
# separate daily_wbb_R_processor.sh. One script, so the two paths cannot drift
# in season handling, logging or the load-bearing commit format.
# The R path does not compute the second-chance columns (pbp possession_number ..
# sc_play_pts, team_box sc_* / opp_sc_*, player_box sc_*; added in Python for
# ACC-2026-0080), so a `-l R` run ships those datasets without them.
while getopts s:e:l: flag; do
  case "${flag}" in
    s) START_YEAR=${OPTARG};;
    e) END_YEAR=${OPTARG};;
    l) LANG_MODE=${OPTARG};;
    *) echo "usage: $0 -s <start> [-e <end>] [-l python|R|derived]" >&2; exit 2;;
  esac
done
END_YEAR=${END_YEAR:-$START_YEAR}
LANG_MODE=${LANG_MODE:-python}
case "$LANG_MODE" in
  python|R) ;;
  # Only the derived datasets, from the committed tree: a backfill of past seasons. It
  # publishes, whatever SDV_PUBLISH_DERIVED says -- somebody asked for it by name.
  derived) SDV_PUBLISH_DERIVED=1;;
  *) echo "::error ::unknown -l '$LANG_MODE' (expected python, R or derived)" >&2; exit 2;;
esac

# The 58GB raw repo can't be checked out in CI -- read it over HTTP like the
# R pipeline did (per-run cache under .wbb_raw_cache/, gitignored).
export WEHOOP_WBB_RAW_ROOT="${WEHOOP_WBB_RAW_ROOT:-https://raw.githubusercontent.com/sportsdataverse/wehoop-wbb-raw/main}"

# Scrape-log conventions: unbuffered + utf-8 so wbb_data_build's timestamped
# log lines land in the Actions console AND the tee'd season logfile live.
export PYTHONUNBUFFERED=1
export PYTHONIOENCODING=utf-8

# Dependency order: pbp/team_box/player_box first (schedules reads their
# game-id sets; shots read the pbp parquet), then the rest.
PY_DATASETS="pbp team_box player_box player_core schedules shots rosters player_season_stats team_season_stats standings game_rosters officials"
# What each python dataset reads out of THIS run's tree (see run_py's skip).
declare -A BUILD_DEPENDS_ON=(
    [team_box]="pbp"
    [player_box]="pbp"
    [shots]="pbp"
    [schedules]="pbp team_box player_box"
    [player_core]="player_box"
    [player_season_stats]="player_box"
)
# First season of each dataset that has one (wbb_data_build.config.FIRST_SEASON): an older season
# has nothing to build, which is not a failure (see run_py).
declare -A BUILD_FIRST_SEASON=(
    [pbp]=2004
    [team_box]=2004
    [player_box]=2004
    [player_season_stats]=2010
    [game_rosters]=2004
    [team_season_stats]=2010
    [officials]=2014
    [rosters]=2026
)
# All three crosswalks (13/14/15) are Python in the default path; `-l R` still
# runs R/wbb_1{3,4,5}_*.R unchanged (design D20 rollback).
PY_CROSSWALKS="team_crosswalk schedule_crosswalk player_crosswalk"
# Derived datasets (ACC-2026-0365) and what each reads out of THIS run's tree. metric_curves
# reads the ncaa_wbb_shots release instead. The daily workflow sets
# SDV_PUBLISH_DERIVED to "1" unless the repo variable of that name is "0".
PY_DERIVED="rolling_windows metric_curves percentiles"
declare -A DERIVED_DEPENDS_ON=(
    [rolling_windows]="shots schedules"
    [percentiles]="team_box schedules"
)
# First season of each (wbb_data_build.config.FIRST_SEASON): an older one is not a failure.
declare -A DERIVED_FIRST_SEASON=(
    [rolling_windows]=2004
    [metric_curves]=2019
    [percentiles]=2004
)
R_ALL_CROSSWALKS=(
  R/wbb_13_team_crosswalk_creation.R
  R/wbb_14_schedule_crosswalk_creation.R
  R/wbb_15_player_crosswalk_creation.R
)
# The `-l R` rollback path. R has no counterpart for player_core (04),
# schedules (05) or shots (06) -- hence the gaps, which are deliberate.
R_DATASETS=(
  R/espn_wbb_01_pbp_creation.R
  R/espn_wbb_02_team_box_creation.R
  R/espn_wbb_03_player_box_creation.R
  R/espn_wbb_07_rosters_creation.R
  R/espn_wbb_08_player_season_stats_creation.R
  R/espn_wbb_09_team_season_stats_creation.R
  R/espn_wbb_10_standings_creation.R
  R/espn_wbb_11_game_rosters_creation.R
  R/espn_wbb_12_officials_creation.R
)

mkdir -p logs
ANY_FAILED=0

# Commit + push, surviving a remote that moved while the build was running.
#
# The previous form pulled BEFORE staging, which can only ever abort: the build
# has just rewritten the tracked parquet/csv files, so `git pull` refuses with
# "Your local changes would be overwritten by merge". It then committed anyway,
# pushed into a non-fast-forward rejection, and swallowed all of it in
# `>/dev/null` with no rc check -- a GREEN job that published nothing. See
# wehoop-wnba-data runs 32192069433 + 32192069566 (2026-08-18).
#
# Order matters: stage and commit FIRST so the tree is clean, and only then
# reconcile with origin. `rebase --merge` rather than `pull --rebase` because
# git's default am backend base64-encodes every parquet blob it replays.
sdv_commit_push() {
  local msg="$1"; shift
  # Rotate any tracked *.log over 50 MiB before staging: GitHub's pre-receive hook rejects a
  # push carrying a blob over 100 MiB, and every later push then carries it too (2026-09-30,
  # cfb_player_stats_logfile_2026.log at 105 MB). A no-op where the droplet helper is absent.
  [ -x "${SDV_ROTATE_LOGS:-/mnt/sdv_repos/bin/rotate_tracked_logs.sh}" ] && "${SDV_ROTATE_LOGS:-/mnt/sdv_repos/bin/rotate_tracked_logs.sh}" -- "$@"
  git add -- "$@" >/dev/null 2>&1 || true
  if git diff --cached --quiet; then
    echo "nothing to commit for: $msg"
    return 0
  fi
  git commit -m "$msg" >/dev/null || { echo "::warning ::commit failed: $msg"; return 1; }

  local attempt out
  for attempt in 1 2 3; do
    if out=$(git push origin HEAD 2>&1); then
      echo "pushed: $msg (attempt $attempt)"
      return 0
    fi
    case $out in *GH001*) break ;; esac  # a file over 100 MiB: retrying cannot succeed
    echo "push rejected (attempt $attempt); syncing with origin"
    git fetch --quiet origin main || true
    if ! git rebase --merge origin/main >/dev/null 2>&1; then
      git rebase --abort >/dev/null 2>&1 || true
      echo "::error ::cannot rebase onto origin/main for: $msg"
      git reset -q --keep HEAD~1 || git reset -q HEAD~1  # drop our commit, as below
      return 1
    fi
  done
  # No size guard before the push (owner, NM-0206/NM-0391): a file over GitHub's 100 MiB limit
  # is rejected here (GH001) and fails the run, with GitHub's reason in the annotation. Then
  # drop our commit AND its file changes (--keep leaves unrelated edits alone): the release
  # already has the file, and a rejected blob left in the tree would ride along in this run's
  # later pushes. HEAD~1, never origin/main: after a failed rebase HEAD sits on the old base,
  # and resetting to origin/main would leave files that undo other writers' pushes.
  local reason
  reason=$(printf '%s\n' "$out" | grep -m1 -E 'GH001|exceeds|declined|error:')
  echo "::error ::push still rejected after $attempt attempt(s): $msg${reason:+ -- $reason}"
  printf '%s\n' "$out" | tail -n 5
  git reset -q --keep HEAD~1 || git reset -q HEAD~1
  return 1
}

# The R stages 01 to 03 hand the season's schedule on through the tree, so a failed one can leave it without its
# flags, and the commit below would push it. git cannot put it back alone (the rds copies are ignored), hence a copy.
# keep_schedule fails when the copy is not complete.
keep_schedule() {
  local f
  [ -d "$2" ] || return 1
  for f in wbb/schedules/*/wbb_schedule_"$1".*; do
    if [ -f "$f" ]; then
      mkdir -p "$2/$(dirname "$f")" && cp -p "$f" "$2/$f" || return 1
    fi
  done
}
# The copy sits under .git, on the tree's own disk and never staged, so putting it back is a rename: it needs no free
# space and never leaves half a file.
put_schedule_back() {
  local f
  for f in wbb/schedules/*/wbb_schedule_"$1".*; do
    [ -f "$2/$f" ] || rm -f "$f"
  done
  for f in "$2"/wbb/schedules/*/wbb_schedule_"$1".*; do
    if [ -f "$f" ]; then
      mv -f "$f" "${f#"$2"/}" || return 1
    fi
  done
}

# Seasons whose shots or schedules were not rebuilt in this run (run_py_derived). A file, because
# each season's block runs in a subshell.
STALE_HISTORY=$(mktemp "/tmp/wehoop_wbb_stale_history.XXXXXX")

for i in $(seq "${START_YEAR}" "${END_YEAR}"); do
  LOGFILE="logs/wehoop_wbb_data_logfile_${i}.log"
  TMPLOG=$(mktemp "/tmp/wehoop_wbb_data_${i}.XXXXXX.log")
  # Tee inside the block writes to /tmp (untracked) so the `git pull` calls
  # don't trip over their own log output being written to a tracked file.
  {
    # main only: a bare pull in CI's one-commit checkout fetches every other branch with its history
    # (16 minutes a run, 2026-12-21)
    git pull origin main >/dev/null
    git config --local user.email "action@github.com"
    git config --local user.name "Github Action"
    SEASON_RC=0
    R_CHAIN_FAILED=0
    # Every input wp_enrich reads out of the tree (pbp, schedules, team_box).
    # A failed build leaves the PREVIOUS run's file in place, so enriching on
    # top of it would publish stale auxiliary data as fresh.
    WP_INPUT_RC=0
    if [ "$LANG_MODE" = "R" ]; then
      if ! SCHEDULE_KEPT=$(mktemp -d "$(git rev-parse --git-dir)/schedule_kept.XXXXXX") || ! keep_schedule "$i" "$SCHEDULE_KEPT"; then
        echo "::warning ::season $i: could not copy the schedule aside, so stages 01 to 03, which change it, do not run"
        SEASON_RC=1; R_CHAIN_FAILED=1; WP_INPUT_RC=1
      fi
    fi
    # Datasets whose build failed this run (rc != 3). A failed build leaves the PREVIOUS
    # tree file in place, so a dataset that reads it (BUILD_DEPENDS_ON) is skipped rather
    # than published from stale input: the boxes' second-chance columns and shots read
    # the pbp, the schedule flags read the pbp/box game ids, player_core and
    # player_season_stats read player_box.
    declare -A DS_FAILED=()
    # Datasets that built nothing this run (rc 4, NOTHING_BUILT_RC: no final game listed yet).
    # Their tree file is the previous run's, so shots and wp_enrich, which read the pbp, skip.
    declare -A DS_EMPTY=()

    # ::group:: markers collapse each dataset in the Actions UI; in the tee'd
    # season logfile they read as plain section headers.
    run_py() {
      local ds="$1"
      local dep
      # Before a dataset's first season there is nothing to build. Marked EMPTY, not failed, so its
      # readers and wp_enrich skip while schedules still builds and publishes (a 2002 run used to
      # lose its rebuilt schedule here).
      if [ "$i" -lt "${BUILD_FIRST_SEASON[$ds]:-0}" ]; then
          echo "::notice ::wbb_data_build $ds starts in ${BUILD_FIRST_SEASON[$ds]}; season $i skipped"
          DS_EMPTY[$ds]=1
          return
      fi
      for dep in ${BUILD_DEPENDS_ON[$ds]:-}; do
          if [ -n "${DS_FAILED[$dep]:-}" ]; then
              echo "::error ::wbb_data_build $ds for season $i skipped: $dep failed this run and $ds reads its tree output"
              DS_FAILED[$ds]=1
              SEASON_RC=1
              case "$ds" in schedules|team_box) WP_INPUT_RC=1;; esac
              return
          fi
      done
      # An empty dependency (rc 4: the schedule loaded, lists no final game, and shows no outage)
      # leaves the tree holding the previous run's file too, so its readers skip like they do
      # after a failure, without failing the run. schedules is the one exception, and only for
      # an EMPTY dependency: it reads the pbp/box game ids for its flags, so after a FAILED
      # dependency it skips (stale ids would ship, loop above); after an empty one no
      # game_json game is listed, so its flags can only be stale tree leftovers from the
      # previous run (the tree files are not removed), and it must keep
      # refreshing before the first game is final. schedules can itself exit 4 only when its
      # schedule lists no game, which holds wp_enrich back (a wp_enrich input built nothing).
      if [ "$ds" != "schedules" ]; then
        for dep in ${BUILD_DEPENDS_ON[$ds]:-}; do
          if [ -n "${DS_EMPTY[$dep]:-}" ]; then
            echo "::notice ::wbb_data_build $ds for season $i skipped: $dep built nothing this run and $ds reads its tree output"
            DS_EMPTY[$ds]=1
            return
          fi
        done
      fi
      # pbp is written to the tree here but published ONLY by the WP enrichment
      # step below (its single writer). publish.py refuses an un-enriched pbp
      # asset, so a plain pbp can never reach the release.
      local pub="--publish"
      [ "$ds" = "pbp" ] && pub=""
      echo "::group::wbb_data_build $ds $i"
      # Packaging moved to the repo root, so no `cd python` and no ../wbb.
      # --allow-empty: a daily run on a date whose schedule lists no games yet
      # (late October) is not a failure. A failed game, or listed games that
      # reshape to nothing, still exits non-zero (wbb_data_build.build).
      # shellcheck disable=SC2086
      uv run python -m wbb_data_build --dataset "$ds" --base wbb -s "$i" -e "$i" --allow-empty $pub || {
        rc=$?
        if [ "$rc" -eq 4 ]; then
          # wbb_data_build.cli.NOTHING_BUILT_RC: no final game listed yet. Not a
          # failure, but the tree file is the previous run's.
          echo "::notice ::wbb_data_build $ds for season $i built nothing (no final game listed yet)"
          DS_EMPTY[$ds]=1
        else
          echo "::warning ::wbb_data_build $ds for season $i exited with code $rc"; SEASON_RC=$rc
          # rc 3 = built and published, only the release check failed
          # (wbb_data_build.cli.GAP_RC): the tree file is fresh.
          if [ "$rc" -ne 3 ]; then DS_FAILED[$ds]=$rc; fi
          case "$ds" in pbp|schedules|team_box)
            if [ "$rc" -ne 3 ]; then WP_INPUT_RC=$rc; fi;;
          esac
        fi
      }
      echo "::endgroup::"
    }
    run_r() {
      local script="$1"
      # 01, 02 and 03 pass the season's schedule on through the tree, each adding its flag, and 03
      # publishes it: after a failed 01 or 02 it would go out without that flag.
      case "$script" in
        *_01_pbp*|*_02_team_box*|*_03_player_box*)
          if [ "$R_CHAIN_FAILED" = "1" ]; then
            echo "::warning ::skipping $script for season $i: the season's schedule was not kept, or an earlier stage that passes it on failed"
            return 0
          fi
          ;;
      esac
      local started
      started=$(mktemp)
      echo "::group::$script $i"
      Rscript "$script" -s "$i" -e "$i" || {
        rc=$?; echo "::warning ::$script for season $i exited with code $rc"; SEASON_RC=$rc
        case "$script" in
          *_01_pbp*|*_02_team_box*|*_03_player_box*)
            R_CHAIN_FAILED=1
            # 03 writes the season's schedule after publishing it and before the all-season files. If it
            # got that far the schedule is complete; otherwise put the previous one back.
            if [[ "$script" != *_03_player_box* ]] \
              || [ -z "$started" ] \
              || [ ! "wbb/schedules/parquet/wbb_schedule_$i.parquet" -nt "$started" ]; then
              put_schedule_back "$i" "$SCHEDULE_KEPT" \
                || echo "::error ::season $i: its earlier schedule could not be put back; check wbb/schedules before the next run"
              WP_INPUT_RC=$rc  # wp_enrich would read the previous run's schedule
            fi
            ;;
        esac
      }
      rm -f "$started"
      echo "::endgroup::"
    }

    # Crosswalks build from LIVE ESPN+Torvik(Bart)+Fox sources and are
    # known-fragile (barttorvik.com bot-blocks automated fetches with a 403 as
    # of 2026-08; see the schedule_crosswalk/player_crosswalk ColumnNotFoundError
    # failures on runs 32204757070/32681421838). Best-effort, matching
    # hoopR-nba-data / hoopR-mbb-data's daily processors: a crosswalk failure
    # warns but does NOT fail the run -- the 11 core datasets are the daily
    # deliverable and publish independently above. These do NOT reuse
    # run_r/run_py, which set SEASON_RC.
    run_r_crosswalk() {
      local script="$1"
      echo "::group::$script $i"
      Rscript "$script" -s "$i" -e "$i" || echo "::warning ::$script for season $i exited with code $? (crosswalk; non-fatal, live external source)"
      echo "::endgroup::"
    }
    run_py_crosswalk() {
      local ds="$1"
      echo "::group::wbb_data_build $ds $i"
      uv run python -m wbb_data_build --dataset "$ds" --base wbb -s "$i" -e "$i" --publish \
        || echo "::warning ::wbb_data_build $ds for season $i exited with code $? (crosswalk; non-fatal, live external source)"
      echo "::endgroup::"
    }

    # Derived datasets read the finished tree, so nothing depends on them. In the daily run a
    # failure warns and never fails the run (the core datasets are the deliverable); a backfill
    # asked for exactly these, so there it does.
    run_py_derived() {
      local ds="$1"
      local dep
      if [ "$i" -lt "${DERIVED_FIRST_SEASON[$ds]}" ]; then
        echo "::notice ::wbb_data_build $ds starts in ${DERIVED_FIRST_SEASON[$ds]}; season $i skipped"
        return
      fi
      # rolling_windows also reads every earlier season, so one that was not rebuilt stops the later ones.
      if [ "$ds" = "rolling_windows" ] && [ -s "$STALE_HISTORY" ]; then
        echo "::notice ::wbb_data_build $ds for season $i skipped: an earlier season's shots or schedules were not rebuilt this run"
        return
      fi
      for dep in ${DERIVED_DEPENDS_ON[$ds]:-}; do
        if [ -n "${DS_FAILED[$dep]:-}${DS_EMPTY[$dep]:-}" ]; then
          if [ "$ds" = "rolling_windows" ]; then echo "$i" >> "$STALE_HISTORY"; fi
          echo "::notice ::wbb_data_build $ds for season $i skipped: $dep was not rebuilt this run and $ds reads its tree output"
          return
        fi
      done
      echo "::group::wbb_data_build $ds $i"
      # --allow-gaps in a backfill only, which publishes season by season. The daily run checks
      # that the release has every season, so a hole a backfill left behind is reported.
      local gaps=""
      if [ "$LANG_MODE" = "derived" ]; then gaps="--allow-gaps"; fi
      # shellcheck disable=SC2086
      uv run python -m wbb_data_build --dataset "$ds" --base wbb -s "$i" -e "$i" --allow-empty $gaps --publish || {
        rc=$?
        if [ "$rc" -eq 4 ]; then
          echo "::notice ::wbb_data_build $ds for season $i built nothing (no final game listed yet)"
        else
          echo "::warning ::wbb_data_build $ds for season $i exited with code $rc (derived dataset; non-fatal in the daily run)"
          if [ "$LANG_MODE" = "derived" ]; then SEASON_RC=$rc; fi
        fi
      }
      echo "::endgroup::"
    }

    if [ "$LANG_MODE" = "derived" ]; then
      echo "derived datasets only: every other dataset keeps its committed tree file"
    elif [ "$LANG_MODE" = "R" ]; then
      for SCRIPT in "${R_DATASETS[@]}"; do run_r "$SCRIPT"; done
      rm -rf "$SCHEDULE_KEPT"
      # Rollback path: every crosswalk, including stages 13-14, runs in R.
      for SCRIPT in "${R_ALL_CROSSWALKS[@]}"; do run_r_crosswalk "$SCRIPT"; done
    else
      for ds in $PY_DATASETS; do run_py "$ds"; done
      for ds in $PY_CROSSWALKS; do run_py_crosswalk "$ds"; done
    fi

    if [ "$LANG_MODE" != "derived" ]; then
    # Last: the schedule master, games_in_data_repo manifest and coverage
    # index, which union the season schedules AFTER every dataset above has
    # been built -- the in_* flags only mean anything once the compilations
    # they describe exist.
    echo "::group::schedule master $i"
    uv run python python/espn_wbb_99_schedule_master_creation.py || {
      rc=$?; echo "::warning ::schedule master exited with code $rc"; SEASON_RC=$rc
    }
    echo "::endgroup::"

    # Win-probability enrichment -- the ONLY publisher of play_by_play_$i:
    # reads the tree pbp/schedules/team_box built above, appends
    # pregame_home_prob + home_win_prob, rewrites parquet/csv/rds and uploads.
    # MUST run after the dataset loop (it needs schedules + team_box) and is
    # FATAL: a pbp that is not enriched is a pbp that is not published (the
    # release keeps the previous enriched asset; the tree still commits the
    # plain build). The old publish-plain-then-re-enrich order stripped the WP
    # columns off the release on every nightly + the 2026-08 history republish,
    # which broke the platform's win-probability page. In `-l R` mode R still
    # uploads the plain pbp itself (piggyback, unguarded), so there this step
    # is the repair, not the writer.
    echo "::group::wp_enrich $i"
    if [ "${WP_INPUT_RC:-0}" != "0" ]; then
      # Never enrich a tree whose inputs failed to rebuild: it holds the
      # previous run's (or a partial) season and would ship as fresh.
      echo "::error ::a wp_enrich input (pbp/schedules/team_box) failed (rc=$WP_INPUT_RC); skipping wp_enrich -- release keeps the previous enriched asset"
    elif [ -n "${DS_EMPTY[pbp]:-}${DS_EMPTY[schedules]:-}${DS_EMPTY[team_box]:-}" ]; then
      # A wp_enrich input built nothing: the tree file is the previous run's, and enriching it
      # would republish it as fresh.
      echo "::notice ::a wp_enrich input (pbp/schedules/team_box) built nothing for season $i this run; skipping wp_enrich -- release keeps its current asset"
    else
      uv run python -m wbb_model_03_wp_enrich -s "$i" -e "$i" || {
        rc=$?; echo "::error ::wp_enrich for season $i exited with code $rc -- pbp NOT published this run"; SEASON_RC=$rc
      }
    fi
    echo "::endgroup::"
    fi  # LANG_MODE != derived

    # Last, so an optional dataset never holds the core ones back.
    if [ "${SDV_PUBLISH_DERIVED:-}" = "1" ] && [ "$LANG_MODE" != "R" ]; then
      for ds in $PY_DERIVED; do run_py_derived "$ds"; done
    fi

    echo "RSCRIPT_RC=$SEASON_RC" > "/tmp/_rc_${i}"
    # Grep-able terminal line for the season logfile (scrape-log convention).
    echo "season $i EXIT=$SEASON_RC"
    # Commit whatever datasets succeeded even if one step errored -- the
    # per-dataset tryCatch/warning handling keeps partial output usable.
    # Owner, 2026-12-13: warn, never fail, once a pbp parquet passes 97 MiB, the
    # point to split the season file before GitHub's 100 MiB limit refuses the push.
    find wbb/pbp -name '*.parquet' -size +97M -exec printf '::warning ::%s is over 97 MiB (GitHub refuses 100 MiB): split the season file\n' {} \; 2>/dev/null || true
    sdv_commit_push "WBB Data update (Start: $i End: $i)" wbb || echo 1 > "/tmp/_push_rc_${i}"
    # A rejected push drops this season's rebuilt shots and schedules from the tree, and later
    # rolling windows read them. A backfill rebuilds neither.
    if [ -s "/tmp/_push_rc_$i" ] && [ "$LANG_MODE" != "derived" ]; then
        echo "$i" >> "$STALE_HISTORY"
    fi
  } 2>&1 | tee "$TMPLOG"
  # A pipeline stage is a subshell: a return code set inside the tee'd block is lost, so
  # the block records a failed tree push in this file and the parent reads it back.
  [ -s "/tmp/_push_rc_${i}" ] && PUSH_RC=1; rm -f "/tmp/_push_rc_${i}"

  RSCRIPT_RC=$(sed 's/RSCRIPT_RC=//' "/tmp/_rc_${i}" 2>/dev/null); rm -f "/tmp/_rc_${i}"
  cp "$TMPLOG" "$LOGFILE"
  sdv_commit_push "WBB Data log update (Start: $i End: $i)" "$LOGFILE" || PUSH_RC=1
  rm -f "$TMPLOG"
  if [ "${RSCRIPT_RC:-0}" != "0" ]; then
    echo "::error ::At least one creation step for season $i exited with code $RSCRIPT_RC"
    ANY_FAILED=1
  fi
done

# ---- Refresh the generated docs the tests job gates on ----
# docs/datasets/*.md embed each season's BUILD STAMP, read from the parquet
# this run just rewrote, and tests.yml gates on those files being current
# (`wbb_data_build.docs --check --no-live`). Nothing regenerated them, so every
# SUCCESSFUL daily run made the docs stale and turned the next tests run red --
# a gate reporting on its own pipeline working. wehoop-wbb-data sat red from
# 2026-09-06 for exactly this: rosters rebuilt, row count unchanged at 9,778,
# only the stamp moved.
#
# Live, not --no-live: offline mode renders the release-metadata fields as an
# em dash (the --check gate ignores them, so it never notices), and committing
# that would erase real information. release_status() swallows every exception
# and returns empty, so a network failure looks exactly like offline mode --
# hence the blank-detector below. Fail closed: keep stale docs over blanked
# ones.
( cd . && uv run python -m wbb_data_build.docs ) || echo "::warning ::docs regeneration failed"
if git diff --quiet -- docs README.md CLAUDE.md; then
  echo "generated docs already current"
elif git diff -- docs README.md CLAUDE.md | grep -q '^+.*| — |'; then
  echo "::warning ::docs regeneration lost release metadata (release API unreachable) -- not committing"
  git checkout -- docs README.md CLAUDE.md
else
  sdv_commit_push "docs: refresh generated dataset tables" docs README.md CLAUDE.md || PUSH_RC=1
fi

# ---- Run summary: updated releases + remaining warnings/errors ----
uv run python -m wbb_data_build.summary -s "$START_YEAR" -e "$END_YEAR" || true
# A rejected push is a FAILED run, not a green one. Release assets upload on a
# separate path and can succeed while the repo mirror is left stale.
if [ "${PUSH_RC:-0}" != "0" ]; then
  echo "::error ::At least one commit failed to reach origin; the repo mirror is stale."
  exit 1
fi
[ "${ANY_FAILED:-0}" = "0" ] || exit 1
