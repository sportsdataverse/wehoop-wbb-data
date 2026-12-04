One-time bootstrap scripts; run manually from the repo root (all paths inside are repo-root-relative).
`Rscript ops/init/0000_create_wehoop_releases_init.R` idempotently creates this repo's release tags on sportsdataverse-data.
`Rscript ops/init/0001_push_existing_release_data.R` backfills already-built `wbb/*/rds/` outputs onto those tags.
The play-by-play outputs under `wbb/pbp/rds/` upload only when `SDV_R_UPLOAD_PBP=1` is set (`SDV_R_UPLOAD_PBP=1 Rscript ops/init/0001_push_existing_release_data.R`); the Python WP stage (`wbb_model_03_wp_enrich`) is the pbp release's only writer otherwise.
