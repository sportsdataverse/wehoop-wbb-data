# season_lines fixtures

Real rows of the published files, cut on 2026-12-25 from the release tags
`espn_womens_college_basketball_player_season_stats` (`lines_*`) and
`espn_womens_college_basketball_player_boxscores` (`box_*`). Nothing is edited; `box_*` keeps only
the columns `season_lines.py` reads.

| season | players | why these |
|---|---|---|
| 2024 | 40, drawn with seed 2024 from those whose box scores hold every game ESPN counts | ESPN's lines are right, so the box scores must reproduce them |
| 2024 | 4705632 | game 401583922 lists the player under both teams |
| 2020 | the five with the most double-doubles in the box scores | ESPN counts none for any of them |
| 2018 | 3146291, 4068442, 4068184 | ESPN has no line for them |
| 2018 | 3056736, 3906826, 4065876 | ESPN has averages without totals, and the box scores hold every game |
| 2018 | 13508 | an ordinary line |
