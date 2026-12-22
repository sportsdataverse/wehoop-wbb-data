"""Builder: WBB field-goal percentage by shot distance (league, team, player).

Reads the ``ncaa_wbb_shots`` release (stats.ncaa.org shot charts, 2019 on), not the tree.
"""

from wbb_data_build.entrypoint import run

DATASET = "metric_curves"

if __name__ == "__main__":
    raise SystemExit(run(DATASET))
