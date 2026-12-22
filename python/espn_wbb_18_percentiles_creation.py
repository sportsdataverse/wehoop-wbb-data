"""Builder: ESPN WBB percentile ladder of team-game rates (99 rows a season).

Reads the built ``team_box`` and ``schedules`` parquets.
"""

from wbb_data_build.entrypoint import run

DATASET = "percentiles"

if __name__ == "__main__":
    raise SystemExit(run(DATASET))
