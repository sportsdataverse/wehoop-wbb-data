"""Builder: ESPN WBB rolling shooting form (last 50 / 200 attempts per player).

Reads the built ``shots`` and ``schedules`` parquets, this season and every one back to 2004.
"""

from wbb_data_build.entrypoint import run

DATASET = "rolling_windows"

if __name__ == "__main__":
    raise SystemExit(run(DATASET))
