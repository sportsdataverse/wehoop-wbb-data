# Model registry

One row per model surface this repo operates (Track C step 1). The WP model
itself is trained and bundled in **sdv-py** (the WBB rule-era WP suite); this
repo's surface is the ENRICHMENT — applying it to the published season pbp in
place, which is how the model reaches consumers (`in_published_data` = the
`espn_womens_college_basketball_pbp` assets themselves).
`tests/test_model_registry.py` keeps this table in lockstep.

| model | artifact(s) | release tag | training data | fitting script | gates at publish | last retrain | cadence |
|---|---|---|---|---|---|---|---|
| WBB per-play win probability (enrichment of the published pbp) | WP columns added in place to `play_by_play_{season}` assets, every original column preserved. Contract 2003–2026; **measured on the release 2026-09-01: only 2024–2026 carry the columns** — every earlier season sampled (2004, 2008, 2012, 2015, 2016, 2020) lost them to the 2026-08 history republish and awaits `wbb_model_03_wp_enrich -s 2003 -e 2023` | `espn_womens_college_basketball_pbp` (no separate model tag) | sdv-py WBB WP training corpus (rule-era models; WBB is HALVES before 2016 — inherited caveat) | `python/wbb_model_03_wp_enrich.py` (wraps `wbb_data_build/wp_enrich.py`) via `scripts/daily_wbb_data_processor.sh` (the pbp asset's ONLY publisher -- the pbp build stage writes the tree and never uploads; the enrichment reads pbp/schedules/team_box from the tree, appends the WP columns, and publishes parquet+csv+rds) | oracle gates live with the model in sdv-py; enrichment invariant: every original column preserved and the row count unchanged; **publish guard** `publish.assert_wp_enriched` (asserted on the parquet FILE about to upload, by every caller incl. dry runs) refuses a pbp asset missing `pregame_home_prob`/`home_win_prob` or below a 0.999 finite-rate floor -- observed 2026-09-01: 1.0 on 2024/2025/2026 (2026 = 2,824,090 plays, 0 nulls, 0 NaN), while the earlier seasons had lost the columns entirely (the strip incident; the guard would have refused it) | model: see sdv-py; enrichment re-applied per run | in-season daily 13:00 UTC (Nov–Apr, `wbb_models_cron.yml`) |

Note: the fitted WP boosters are registered where they are trained (sdv-py);
this registry deliberately covers only what this repo owns — the enrichment
op and its schedule.

## Publish gates & derived columns (added 2026-09-01; every constant cites the observation that set it)

- **`wbb_ratings` — absolute level-band gate** (`wbb_model_publish.builders.assert_ratings_level`), the scale
  check beside sdv-py's rank (Spearman) gates, which are blind to any monotone rescale. Over the qualified subset
  (teams with `games >= 10` — the D1 core; the full frame carries every opponent ever seen), the season must have
  mean `adj_o` in [85, 105], mean `adj_d` in [80, 100], mean `adj_em` in [-12, 12], sd `adj_em` in [14, 28], mean
  `adj_tempo` in [64, 78], and no non-finite value (checked before the applicability floor); the band check applies
  once >= 150 teams qualify, logged as not-applied below that. Observed on the published 2017–2026 assets (the
  full-coverage era) + 2024/2025/2026 in-season engine snapshots: qualified teams 333–363 (151+ from ~Dec 10–20),
  mean adj_o 91.9–97.6, mean adj_d 86.95–94.2, mean adj_em −1.2–10.6, sd adj_em 18.1–23.1, mean adj_tempo 69.9–72.6.
  **Deliberate consequences, recorded rather than papered over:** `wbb_ratings_2015.parquet` (335/335 teams NaN) was
  refused; the 2008 asset (158 core teams, mean adj_o 119.4, mean adj_tempo 54.5) was refused; 2009–2016 (45–101 core
  teams) sit below the applicability floor. These are inputs to repair, not reasons to widen a band. Per-season record
  lands in the card (`gates_by_season`). **Both refusals are now repaired at the source (2026-09-02) — see the row
  below.**
- **`wbb_ratings` — season floor 2009 (`MIN_SEASON_RATINGS`; raised from 2008 to 2013 on 2026-09-02, lowered to 2009 on
  2026-09-30)** and the two refused seasons diagnosed:
  - *2015 (all-NaN)*: ESPN shipped one boxscore shell for game `400768032` (2015-03-10) — a final score with FGA,
    OREB, TO and FTA all zero — so `poss == 0` and its efficiency was `+inf`. The adjustment fixed point centres on
    the data's own mean and `mean([…, inf]) == inf`, so **every** team went non-finite while `raw_o`/`raw_d` (per-team
    sums that never touch the mean) stayed finite. sdv-py now drops non-positive-possession rows with a warning;
    re-run of the real season: 78/78 qualified teams non-finite → **0**, mean adj_o 96.587, adj_d 90.088, adj_em 6.500,
    adj_tempo 70.306, sd adj_em 12.212 (2014 = 98.8/91.5/71.3, 2016 = 96.9/89.2/70.3), and `wbb_player_value_2015`
    comes back 3,954 rows with **0** non-finite box BPM (the published asset has 974 NaN rows).
  - *2008–2012 (out of band)*: the released `wbb_team_box` `turnovers` column is **0 in 100% of rows** through 2012
    and populated from 2013 — a schema gap wearing a zero, so no null check saw it. The possession estimate then
    omits its turnover term (poss 54.6 vs ~70.9; efficiency inflated ~1.29×). Zeroing turnovers on a real modern
    season reproduces it exactly (2017: mean adj_o 91.9 → 118.6, adj_tempo 69.9 → 54.1; 2026: 93.2 → 121.1,
    70.8 → 54.5). Not recoverable: every box possession formula needs TO, the 2008 player box is 99.8% zeros, and
    2010/2012 player sums reach only 11.5–11.9 vs the modern 15.8–16.4 team level. So 2008–2012 are **not ratable**;
    sdv-py raises `InsufficientInputError` and the floor is 2013. The published 2008–2012 assets are wrong-unit
    (points per 100 non-turnover possessions) and are a maintainer decision to unpublish/replace.
    **Corrected 2026-09-30: 2009–2012 WERE recoverable.** ESPN files those seasons' team turnovers under
    `teamTurnovers` (released as `team_turnovers`; pbp turnover counts match it 91–96% exactly), a key the player-box
    sums above never read. sdv-py #622 takes `team_turnovers` row by row when `turnovers` and `total_turnovers` are
    both 0, drops any game still at 0 turnovers, and refuses a season when more than 10% of its games are dropped.
    Republished: tempo 70.9–72.3, adj_o 92.0–94.5 (2013 = 70.8 / 91.9); Spearman vs the old assets 0.988–0.997;
    2009 drops 99 of 1,295 games. 2008 has no turnovers under any key in the box or the pbp (stats.ncaa.org has
    only season totals), so it stays refused; the owner withdrew the asset and its 354 DB rows on 2026-09-29.
  - *2018 (a quieter instance of the same shell defect)*: three games (`400998743`, `400994687`,
    `400998215`) carry a shell on ONE side only, so the pairwise possession average stayed positive and no
    gate fired — but both teams were scored against half the real possessions. Measured on the published
    asset: four per-game efficiencies over 200 (272.7, 258.6, 1176.5, 1452.2) and a season `raw_o` of 137.6.
    sdv-py now requires BOTH sides' possession estimates to be positive: 6 rows dropped from 3 games, max
    season raw_o 137.6 → 123.2, mean adj_o 93.040 → 92.768, tempo 70.000 → 70.021. Republished 2026-09-30.
  - *2009–2016 (too few games, repaired 2026-12-23, NM-0563)*: ESPN has a team box for 13–33% of these games, so a team
    was rated on 2 to 7. sdv-py #1842 and #1848 add the Division I games of the `ncaa_wbb_team_box` release for 2011–2016 and rate
    2009 and 2010 from final scores (no NCAA box in 2009; the 2010 file holds real numbers for 109 of 5,398 games until its
    2027 rebuild). Now 343–349 core teams on about 30 games each and the level gate runs on every season: 2011–2016 mean
    adj_o 88.6–94.0, adj_d 89.6–95.1, adj_tempo 69.0–70.8, sd adj_em 17.3–18.7. In a score-only season adj_o, adj_d,
    adj_tempo, raw_o, raw_d and the two side blends must be null (`SCORE_ONLY_NULL`); adj_em keeps its band and spread check.
  - *Gate note (not lowered):* the applicability floor (>= 150 qualified teams) meant only 2008 tripped the band —
    2009–2012, equally distorted, logged "not applied" (66–78 core teams). A level band cannot police a season the
    band never runs on; the input-schema guard is what closes that.
- **`wbb_player_value` — additive `qualified` flag** (`min >= 300`; `builders.QUALIFIED_MIN_MINUTES`), never a
  filter: every published column and row is preserved. Derived from the published 2014–2026 assets (finite rows;
  2015 is entirely NaN — see below): sd(box_bpm) by minutes bin 7.84 (0–25) → 5.01 (100–150) → 4.69 (250–300) →
  4.59 (300–350) → 4.51 (600–800) → 4.50 (800–1000); 300 is the first bin within 2% of the 600–800 plateau (the MBB
  twin lands on the same floor at 10%); same-player YoY r 0.54 (all) / 0.818 (>= 300) / 0.830 (>= 500); >= 300 keeps
  88.1% of 2026 minutes (36.3% of rows). The engine's own fit floor (artifact `min_minutes` = 150) governs team-sum
  weights only.
- **`wbb_player_value_coefficients.json`** (additive asset on the same tag; `builders.write_player_value_coefficients`):
  the fitted box-BPM artifact — 16 `feature_cols`, `obpm_coef`/`dbpm_coef` as [intercept, *slopes] on standardized
  z-clipped features (so |slope| = BPM per SD = coefficient importance), `feature_mean`/`feature_sd`, `lambda_o`/`lambda_d`
  (3/3), `min_minutes` 150, `z_clip` 4, `train_seasons` [2025, 2026] — plus the sportsdataverse version, the artifact's
  canonical-JSON sha256 and the write time.
- **Known data gaps (not gate failures):** the *published* `wbb_ratings_2015` is all-NaN and propagates — all 974 rows
  of the published `wbb_player_value_2015` carry a NaN box BPM. The cause is fixed in the engine (2026-09-02, above);
  the assets stay wrong until a republish.
- **`espn_womens_college_basketball_pbp` — WP publish guard**: see the row above (`publish.assert_wp_enriched`).
- **`wbb_team_adjustment_ledger`: sum gate** (`builders.assert_ledger_adds_up`): one row per side of every game,
  finite ratings, a name on every row, at least 300 teams, and each team's shares within 1e-6 of its `adj_em`.
  Observed on 2017 to 2027 built 2026-12-22: 354 to 663 teams, largest sum gap 9.5e-13. A season that can't be
  rated before Dec 1 is skipped (in 2022, 2026 and 2027 the linked group reached 470+ teams by the tenth day); from
  Dec 1 on it is an error. A season with enough teams that fails any other check is an error on every date. The card
  records the sha256 of each season's file, so a published file can be matched to its gate record.

## Operability (Track C steps 2–6)

- `models/manifest.yaml` — single home for the model/stage list (guarded by `tests/test_model_manifest.py`).
- One model = one numbered pipeline, flat in `python/` beside the data stages; run subsets with `scripts/wbb_models.sh`.
- Compute-on-demand / enrichment surfaces: no fitted artifacts to commit, no fingerprint skip (living upstream inputs), card sidecars carry per-publish metadata.
- `wbb_ratings` + `wbb_player_value` + `wbb_team_adjustment_ledger` rows: see `models/manifest.yaml` (stages 01/02/04 wrap `wbb_model_publish ratings` / `player-value` / `adjustment-ledger`, wired via `wbb_models_cron.yml`); engines + gates live in sdv-py, card sidecars per publish.
