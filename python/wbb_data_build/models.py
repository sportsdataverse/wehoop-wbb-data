"""Typed schema declarations for every Python-built WBB dataset.

These declare the SCHEMA, not the rows. ``polars_schema()`` converts a model to
a ``pl.Schema`` that the build path asserts frame-level; row-level pydantic
validation over a multi-million-row pbp frame is a performance trap and is not
the build path.

Generated from the real built parquets, then kept by hand. Every ``*_id`` field
is ``int``, and ``polars_schema()`` resolves an id ``int`` to **Int32** rather
than the generic Int64, because ids are canonicalized to Int32 at the write
boundary (see ``wbb_data_build.ids``) -- the released assets shipped the same id
as Int32, Int64 and String across different datasets, which made them
unjoinable. Int32 is the width those assets already carry and the width the R
chain writes.

Strict mode is deliberate: without it pydantic coerces "401811123" to int and
5 to 5.0, which is exactly the id-dtype class this repo keeps hitting.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import polars as pl
from pydantic import BaseModel, ConfigDict

from wbb_data_build.ids import is_id_column

#: (dataset, column) ids that do NOT fit Int32 and stay Int64.
#:
#: ESPN's play-by-play ``id`` is not a counter -- it is the game id with a
#: sequence appended, so it runs to 18 digits (401804836115156657 in the 2026
#: fixture) against an Int32 ceiling of 2,147,483,647. ``ids.canonicalize_ids``
#: already refuses to narrow it at runtime (the range check is exactly for
#: this, and non-strict mode leaves the column alone), so this set is what
#: keeps the DECLARATION honest about it -- without it, ``check_frame`` reports
#: a correct Int64 column as a narrowing violation on every pbp build.
#:
#: Keyed by (dataset, column), not column name: `id` means different things in
#: different datasets, and a blanket exemption would silently stop narrowing an
#: `id` that fits perfectly well.
WIDE_IDS: frozenset[tuple[str, str]] = frozenset({("pbp", "id")})

#: (dataset, column) ids that are TEXT by contract: the derived datasets share one table shape
#: across the four leagues, `id_source` names the namespace, and the registry does not
#: canonicalize them.
TEXT_IDS: frozenset[tuple[str, str]] = frozenset(
    (dataset, column)
    for dataset in ("rolling_windows", "metric_curves")
    for column in ("entity_id", "team_id")
)

_PL_TYPES: dict[type, pl.DataType] = {
    str: pl.Utf8,
    int: pl.Int64,
    float: pl.Float64,
    bool: pl.Boolean,
    date: pl.Date,
    datetime: pl.Datetime(time_unit="us", time_zone="America/New_York"),
}


class WbbDataset(BaseModel):
    """Base: strict types, unknown fields ignored."""

    model_config = ConfigDict(strict=True, extra="ignore")


class Pbp(WbbDataset):
    """Released as ``espn_womens_college_basketball_pbp`` / ``play_by_play_{season}``."""

    game_play_number: Optional[int] = None
    id: Optional[int] = None
    sequence_number: Optional[int] = None
    type_id: Optional[int] = None
    type_text: Optional[str] = None
    text: Optional[str] = None
    away_score: Optional[int] = None
    home_score: Optional[int] = None
    period_number: Optional[int] = None
    period_display_value: Optional[str] = None
    clock_display_value: Optional[str] = None
    scoring_play: Optional[bool] = None
    score_value: Optional[int] = None
    wallclock: Optional[str] = None
    shooting_play: Optional[bool] = None
    coordinate_x_raw: Optional[float] = None
    coordinate_y_raw: Optional[float] = None
    points_attempted: Optional[int] = None
    short_description: Optional[str] = None
    team_id: Optional[int] = None
    athlete_id_1: Optional[int] = None
    athlete_id_2: Optional[int] = None
    game_id: Optional[int] = None
    season: Optional[int] = None
    season_type: Optional[int] = None
    home_team_id: Optional[int] = None
    home_team_name: Optional[str] = None
    home_team_mascot: Optional[str] = None
    home_team_abbrev: Optional[str] = None
    home_team_name_alt: Optional[str] = None
    away_team_id: Optional[int] = None
    away_team_name: Optional[str] = None
    away_team_mascot: Optional[str] = None
    away_team_abbrev: Optional[str] = None
    away_team_name_alt: Optional[str] = None
    game_spread: Optional[float] = None
    home_favorite: Optional[bool] = None
    game_spread_available: Optional[bool] = None
    home_team_spread: Optional[float] = None
    qtr: Optional[int] = None
    time: Optional[str] = None
    clock_minutes: Optional[int] = None
    clock_seconds: Optional[int] = None
    home_timeout_called: Optional[bool] = None
    away_timeout_called: Optional[bool] = None
    half: Optional[int] = None
    game_half: Optional[int] = None
    lag_qtr: Optional[int] = None
    lead_qtr: Optional[int] = None
    lag_half: Optional[int] = None
    lead_half: Optional[int] = None
    start_quarter_seconds_remaining: Optional[int] = None
    start_half_seconds_remaining: Optional[int] = None
    start_game_seconds_remaining: Optional[int] = None
    end_quarter_seconds_remaining: Optional[int] = None
    end_half_seconds_remaining: Optional[int] = None
    end_game_seconds_remaining: Optional[int] = None
    period: Optional[int] = None
    coordinate_x: Optional[float] = None
    coordinate_y: Optional[float] = None
    game_date: Optional[date] = None
    game_date_time: Optional[datetime] = None
    athlete_name_1: Optional[str] = None
    athlete_name_2: Optional[str] = None
    athlete_name_3: Optional[str] = None
    score_source: Optional[str] = None
    # sportsdataverse-py #1412: second-chance play flags (reshapers.pbp_with_second_chance)
    possession_number: Optional[int] = None
    offense_team_id: Optional[int] = None
    chance_number: Optional[int] = None
    is_second_chance_possession: Optional[bool] = None
    is_second_chance_play: Optional[bool] = None
    sc_play_pts: Optional[int] = None

class Schedules(WbbDataset):
    """Released as ``espn_womens_college_basketball_schedules`` / ``wbb_schedule_{season}``."""

    id: Optional[int] = None
    uid: Optional[str] = None
    date: Optional[str] = None
    attendance: Optional[float] = None
    time_valid: Optional[bool] = None
    neutral_site: Optional[bool] = None
    conference_competition: Optional[bool] = None
    play_by_play_available: Optional[bool] = None
    recent: Optional[bool] = None
    start_date: Optional[str] = None
    broadcast: Optional[str] = None
    highlights: Optional[str] = None
    notes_type: Optional[str] = None
    notes_headline: Optional[str] = None
    broadcast_market: Optional[str] = None
    broadcast_name: Optional[str] = None
    type_id: Optional[int] = None
    type_abbreviation: Optional[str] = None
    venue_id: Optional[int] = None
    venue_full_name: Optional[str] = None
    venue_address_city: Optional[str] = None
    venue_address_state: Optional[str] = None
    venue_indoor: Optional[bool] = None
    status_clock: Optional[float] = None
    status_display_clock: Optional[str] = None
    status_period: Optional[float] = None
    status_type_id: Optional[int] = None
    status_type_name: Optional[str] = None
    status_type_state: Optional[str] = None
    status_type_completed: Optional[bool] = None
    status_type_description: Optional[str] = None
    status_type_detail: Optional[str] = None
    status_type_short_detail: Optional[str] = None
    format_regulation_periods: Optional[float] = None
    home_id: Optional[int] = None
    home_uid: Optional[str] = None
    home_location: Optional[str] = None
    home_name: Optional[str] = None
    home_abbreviation: Optional[str] = None
    home_display_name: Optional[str] = None
    home_short_display_name: Optional[str] = None
    home_color: Optional[str] = None
    home_alternate_color: Optional[str] = None
    home_is_active: Optional[bool] = None
    home_venue_id: Optional[int] = None
    home_logo: Optional[str] = None
    home_conference_id: Optional[int] = None
    home_score: Optional[int] = None
    home_winner: Optional[bool] = None
    home_current_rank: Optional[float] = None
    home_linescores: Optional[str] = None
    home_records: Optional[str] = None
    away_id: Optional[int] = None
    away_uid: Optional[str] = None
    away_location: Optional[str] = None
    away_name: Optional[str] = None
    away_abbreviation: Optional[str] = None
    away_display_name: Optional[str] = None
    away_short_display_name: Optional[str] = None
    away_color: Optional[str] = None
    away_alternate_color: Optional[str] = None
    away_is_active: Optional[bool] = None
    away_venue_id: Optional[int] = None
    away_logo: Optional[str] = None
    away_conference_id: Optional[int] = None
    away_score: Optional[int] = None
    away_winner: Optional[bool] = None
    away_current_rank: Optional[float] = None
    away_linescores: Optional[str] = None
    away_records: Optional[str] = None
    game_id: Optional[int] = None
    season: Optional[int] = None
    season_type: Optional[int] = None
    status_type_alt_detail: Optional[str] = None
    tournament_id: Optional[int] = None
    groups_id: Optional[int] = None
    groups_name: Optional[str] = None
    groups_short_name: Optional[str] = None
    groups_is_conference: Optional[bool] = None
    game_json: Optional[bool] = None
    game_json_url: Optional[str] = None
    game_date_time: Optional[datetime] = None
    game_date: Optional[date] = None
    PBP: Optional[bool] = None
    team_box: Optional[bool] = None
    player_box: Optional[bool] = None

class Shots(WbbDataset):
    """Released as ``espn_womens_college_basketball_shots`` / ``shots_{season}``."""

    game_id: Optional[int] = None
    season: Optional[int] = None
    period_number: Optional[int] = None
    clock_display_value: Optional[str] = None
    team_id: Optional[int] = None
    athlete_id_1: Optional[int] = None
    athlete_id_2: Optional[int] = None
    type_id: Optional[int] = None
    type_text: Optional[str] = None
    scoring_play: Optional[bool] = None
    score_value: Optional[int] = None
    coordinate_x: Optional[float] = None
    coordinate_y: Optional[float] = None
    coordinate_x_raw: Optional[float] = None
    coordinate_y_raw: Optional[float] = None
    athlete_name_1: Optional[str] = None
    athlete_name_2: Optional[str] = None
    team_name: Optional[str] = None
    team_mascot: Optional[str] = None
    team_abbrev: Optional[str] = None

class TeamBox(WbbDataset):
    """Released as ``espn_womens_college_basketball_team_boxscores`` / ``team_box_{season}``."""

    game_id: Optional[int] = None
    season: Optional[int] = None
    season_type: Optional[int] = None
    game_date: Optional[date] = None
    game_date_time: Optional[datetime] = None
    team_id: Optional[int] = None
    team_uid: Optional[str] = None
    team_slug: Optional[str] = None
    team_location: Optional[str] = None
    team_name: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    team_short_display_name: Optional[str] = None
    team_color: Optional[str] = None
    team_alternate_color: Optional[str] = None
    team_logo: Optional[str] = None
    team_home_away: Optional[str] = None
    team_score: Optional[int] = None
    team_winner: Optional[bool] = None
    assists: Optional[int] = None
    blocks: Optional[int] = None
    defensive_rebounds: Optional[int] = None
    fast_break_points: Optional[str] = None
    field_goal_pct: Optional[float] = None
    field_goals_made: Optional[int] = None
    field_goals_attempted: Optional[int] = None
    fouls: Optional[int] = None
    free_throw_pct: Optional[float] = None
    free_throws_made: Optional[int] = None
    free_throws_attempted: Optional[int] = None
    largest_lead: Optional[str] = None
    lead_changes: Optional[str] = None
    lead_percentage: Optional[str] = None
    offensive_rebounds: Optional[int] = None
    points_in_paint: Optional[str] = None
    steals: Optional[int] = None
    team_turnovers: Optional[int] = None
    technical_fouls: Optional[int] = None
    three_point_field_goal_pct: Optional[float] = None
    three_point_field_goals_made: Optional[int] = None
    three_point_field_goals_attempted: Optional[int] = None
    total_rebounds: Optional[int] = None
    total_technical_fouls: Optional[int] = None
    total_turnovers: Optional[int] = None
    turnover_points: Optional[str] = None
    turnovers: Optional[int] = None
    opponent_team_id: Optional[int] = None
    opponent_team_uid: Optional[str] = None
    opponent_team_slug: Optional[str] = None
    opponent_team_location: Optional[str] = None
    opponent_team_name: Optional[str] = None
    opponent_team_abbreviation: Optional[str] = None
    opponent_team_display_name: Optional[str] = None
    opponent_team_short_display_name: Optional[str] = None
    opponent_team_color: Optional[str] = None
    opponent_team_alternate_color: Optional[str] = None
    opponent_team_logo: Optional[str] = None
    opponent_team_score: Optional[int] = None
    # sportsdataverse-py #1412: second-chance team columns (reshapers.team_box_with_second_chance)
    sc_poss: Optional[int] = None
    sc_fga: Optional[int] = None
    sc_fgm: Optional[int] = None
    sc_fg3a: Optional[int] = None
    sc_fg3m: Optional[int] = None
    sc_fta: Optional[int] = None
    sc_ftm: Optional[int] = None
    sc_fg_pts: Optional[int] = None
    sc_ft_pts: Optional[int] = None
    sc_pts: Optional[int] = None
    sc_ast: Optional[int] = None
    sc_pts_unattributed: Optional[int] = None
    sc_fg_pct: Optional[float] = None
    sc_fg3_pct: Optional[float] = None
    sc_ft_pct: Optional[float] = None
    sc_ppp: Optional[float] = None
    opp_sc_poss: Optional[int] = None
    opp_sc_fga: Optional[int] = None
    opp_sc_fgm: Optional[int] = None
    opp_sc_fg3a: Optional[int] = None
    opp_sc_fg3m: Optional[int] = None
    opp_sc_fta: Optional[int] = None
    opp_sc_ftm: Optional[int] = None
    opp_sc_fg_pts: Optional[int] = None
    opp_sc_ft_pts: Optional[int] = None
    opp_sc_pts: Optional[int] = None
    opp_sc_ast: Optional[int] = None
    opp_sc_fg_pct: Optional[float] = None
    opp_sc_ppp: Optional[float] = None

class PlayerBox(WbbDataset):
    """Released as ``espn_womens_college_basketball_player_boxscores`` / ``player_box_{season}``."""

    game_id: Optional[int] = None
    season: Optional[int] = None
    season_type: Optional[int] = None
    game_date: Optional[date] = None
    game_date_time: Optional[datetime] = None
    athlete_id: Optional[int] = None
    athlete_display_name: Optional[str] = None
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    team_location: Optional[str] = None
    team_short_display_name: Optional[str] = None
    minutes: Optional[float] = None
    field_goals_made: Optional[int] = None
    field_goals_attempted: Optional[int] = None
    three_point_field_goals_made: Optional[int] = None
    three_point_field_goals_attempted: Optional[int] = None
    free_throws_made: Optional[int] = None
    free_throws_attempted: Optional[int] = None
    offensive_rebounds: Optional[int] = None
    defensive_rebounds: Optional[int] = None
    rebounds: Optional[int] = None
    assists: Optional[int] = None
    steals: Optional[int] = None
    blocks: Optional[int] = None
    turnovers: Optional[int] = None
    fouls: Optional[int] = None
    points: Optional[int] = None
    starter: Optional[bool] = None
    ejected: Optional[bool] = None
    did_not_play: Optional[bool] = None
    active: Optional[bool] = None
    athlete_jersey: Optional[str] = None
    athlete_short_name: Optional[str] = None
    athlete_headshot_href: Optional[str] = None
    athlete_position_name: Optional[str] = None
    athlete_position_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    team_uid: Optional[str] = None
    team_slug: Optional[str] = None
    team_logo: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_color: Optional[str] = None
    team_alternate_color: Optional[str] = None
    home_away: Optional[str] = None
    team_winner: Optional[bool] = None
    team_score: Optional[int] = None
    opponent_team_id: Optional[int] = None
    opponent_team_name: Optional[str] = None
    opponent_team_location: Optional[str] = None
    opponent_team_display_name: Optional[str] = None
    opponent_team_abbreviation: Optional[str] = None
    opponent_team_logo: Optional[str] = None
    opponent_team_color: Optional[str] = None
    opponent_team_alternate_color: Optional[str] = None
    opponent_team_score: Optional[int] = None
    # sportsdataverse-py #1412: second-chance player columns (reshapers.player_box_with_second_chance)
    sc_fga: Optional[int] = None
    sc_fgm: Optional[int] = None
    sc_fg3a: Optional[int] = None
    sc_fg3m: Optional[int] = None
    sc_fta: Optional[int] = None
    sc_ftm: Optional[int] = None
    sc_fg_pts: Optional[int] = None
    sc_ft_pts: Optional[int] = None
    sc_pts: Optional[int] = None
    sc_ast: Optional[int] = None
    sc_fg_pct: Optional[float] = None

class Rosters(WbbDataset):
    """Released as ``espn_womens_college_basketball_rosters`` / ``rosters_{season}``."""

    season: Optional[int] = None
    team_id: Optional[int] = None
    team_slug: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    team_short_display_name: Optional[str] = None
    team_color: Optional[str] = None
    team_alternate_color: Optional[str] = None
    team_logo: Optional[str] = None
    athlete_id: Optional[int] = None
    uid: Optional[str] = None
    guid: Optional[str] = None
    full_name: Optional[str] = None
    display_name: Optional[str] = None
    short_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    jersey: Optional[str] = None
    position_abbreviation: Optional[str] = None
    position_name: Optional[str] = None
    position_id: Optional[int] = None
    height: Optional[str] = None
    weight: Optional[str] = None
    age: Optional[str] = None
    date_of_birth: Optional[str] = None
    birth_place_city: Optional[str] = None
    birth_place_state: Optional[str] = None
    birth_place_country: Optional[str] = None
    experience_years: Optional[str] = None
    experience_display_value: Optional[str] = None
    headshot_href: Optional[str] = None
    headshot_alt: Optional[str] = None
    link_web: Optional[str] = None
    status_id: Optional[int] = None
    status_name: Optional[str] = None
    status_type: Optional[str] = None

class PlayerSeasonStats(WbbDataset):
    """Released as ``espn_womens_college_basketball_player_season_stats`` / ``player_season_stats_{season}``."""

    season: Optional[int] = None
    athlete_id: Optional[int] = None
    athlete_display_name: Optional[str] = None
    athlete_first_name: Optional[str] = None
    athlete_last_name: Optional[str] = None
    athlete_position_abbreviation: Optional[str] = None
    athlete_jersey: Optional[str] = None
    team_id: Optional[int] = None
    team_display_name: Optional[str] = None
    category: Optional[str] = None
    stat_label: Optional[str] = None
    stat_name: Optional[str] = None
    stat_display_name: Optional[str] = None
    stat_description: Optional[str] = None
    display_value: Optional[str] = None
    value: Optional[float] = None
    stat_source: Optional[str] = None

class PlayerCore(WbbDataset):
    """Released as ``espn_womens_college_basketball_player_core`` / ``player_core_{season}``."""

    season: Optional[int] = None
    athlete_id: Optional[int] = None
    guid: Optional[str] = None
    uid: Optional[str] = None
    slug: Optional[str] = None
    type: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    display_name: Optional[str] = None
    short_name: Optional[str] = None
    height: Optional[float] = None
    display_height: Optional[str] = None
    weight: Optional[float] = None
    display_weight: Optional[str] = None
    age: Optional[int] = None
    date_of_birth: Optional[str] = None
    birth_city: Optional[str] = None
    birth_state: Optional[str] = None
    birth_country: Optional[str] = None
    jersey: Optional[str] = None
    position_id: Optional[int] = None
    position_name: Optional[str] = None
    position_abbreviation: Optional[str] = None
    position_display_name: Optional[str] = None
    college_id: Optional[int] = None
    current_team_id: Optional[int] = None
    headshot_href: Optional[str] = None
    experience_years: Optional[int] = None
    status_id: Optional[int] = None
    status_name: Optional[str] = None
    status_type: Optional[str] = None
    draft_year: Optional[int] = None
    draft_round: Optional[int] = None
    draft_selection: Optional[int] = None
    active: Optional[bool] = None

class TeamSeasonStats(WbbDataset):
    """Released as ``espn_womens_college_basketball_team_season_stats`` / ``team_season_stats_{season}``."""

    season: Optional[int] = None
    team_id: Optional[int] = None
    team_slug: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    team_short_display_name: Optional[str] = None
    team_color: Optional[str] = None
    team_alternate_color: Optional[str] = None
    team_logo: Optional[str] = None
    category: Optional[str] = None
    stat_label: Optional[str] = None
    stat_name: Optional[str] = None
    stat_display_name: Optional[str] = None
    stat_description: Optional[str] = None
    display_value: Optional[str] = None
    value: Optional[float] = None

class Standings(WbbDataset):
    """Released as ``espn_womens_college_basketball_standings`` / ``standings_{season}``."""

    season: Optional[int] = None
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    group_abbreviation: Optional[str] = None
    group_short_name: Optional[str] = None
    team_id: Optional[int] = None
    team_uid: Optional[str] = None
    team_slug: Optional[str] = None
    team_location: Optional[str] = None
    team_name: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    team_short_display_name: Optional[str] = None
    team_color: Optional[str] = None
    team_alternate_color: Optional[str] = None
    team_logo: Optional[str] = None
    stat_name: Optional[str] = None
    stat_display_name: Optional[str] = None
    stat_short_display_name: Optional[str] = None
    stat_description: Optional[str] = None
    stat_abbreviation: Optional[str] = None
    stat_type: Optional[str] = None
    display_value: Optional[str] = None
    value: Optional[float] = None

class GameRosters(WbbDataset):
    """Released as ``espn_womens_college_basketball_game_rosters`` / ``game_rosters_{season}``."""

    season: Optional[int] = None
    game_id: Optional[int] = None
    team_id: Optional[int] = None
    team_slug: Optional[str] = None
    team_abbreviation: Optional[str] = None
    team_display_name: Optional[str] = None
    home_away: Optional[str] = None
    athlete_id: Optional[int] = None
    athlete_uid: Optional[str] = None
    athlete_guid: Optional[str] = None
    athlete_display_name: Optional[str] = None
    athlete_short_name: Optional[str] = None
    athlete_first_name: Optional[str] = None
    athlete_last_name: Optional[str] = None
    athlete_jersey: Optional[str] = None
    athlete_position: Optional[str] = None
    athlete_headshot: Optional[str] = None
    starter: Optional[bool] = None
    did_not_play: Optional[bool] = None
    active: Optional[bool] = None
    ejected: Optional[bool] = None
    reason: Optional[str] = None

class Officials(WbbDataset):
    """Released as ``espn_womens_college_basketball_officials`` / ``officials_{season}``."""

    season: Optional[int] = None
    game_id: Optional[int] = None
    official_id: Optional[int] = None
    official_uid: Optional[str] = None
    official_full_name: Optional[str] = None
    official_display_name: Optional[str] = None
    official_first_name: Optional[str] = None
    official_last_name: Optional[str] = None
    official_order: Optional[int] = None
    position_name: Optional[str] = None
    position_display_name: Optional[str] = None

class RollingWindows(WbbDataset):
    """Released as ``espn_womens_college_basketball_rolling_windows`` / ``rolling_windows_{season}``.

    ``sportsdataverse.analytics.rolling_windows.OUTPUT_SCHEMA`` + ``id_source``.
    """

    season: Optional[int] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None
    team_id: Optional[str] = None
    metric: Optional[str] = None
    window_unit: Optional[str] = None
    window_n: Optional[int] = None
    cur: Optional[float] = None
    prev: Optional[float] = None
    season_start: Optional[float] = None
    career_baseline: Optional[float] = None
    delta_prev: Optional[float] = None
    delta_season: Optional[float] = None
    delta_career: Optional[float] = None
    delta_prev_rank: Optional[int] = None
    n: Optional[int] = None
    qualified: Optional[bool] = None
    last_event_date: Optional[date] = None
    as_of_date: Optional[date] = None
    id_source: Optional[str] = None


class MetricCurves(WbbDataset):
    """Released as ``ncaa_wbb_metric_curves`` / ``metric_curves_{season}``.

    ``sportsdataverse.analytics.metric_curves.OUTPUT_SCHEMA``.
    """

    season: Optional[int] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None
    team_id: Optional[str] = None
    id_source: Optional[str] = None
    metric: Optional[str] = None
    down: Optional[int] = None
    x_lo: Optional[float] = None
    x_hi: Optional[float] = None
    attempts: Optional[int] = None
    successes: Optional[int] = None
    rate: Optional[float] = None
    epa_per_att: Optional[float] = None


class Percentiles(WbbDataset):
    """Released as ``espn_womens_college_basketball_percentiles`` / ``percentiles_{season}``.

    ``sportsdataverse.analytics.basketball_percentiles.PERCENTILES_SCHEMA``.
    """

    pctile: Optional[float] = None
    pts: Optional[float] = None
    possessions: Optional[float] = None
    pace: Optional[float] = None
    off_rtg: Optional[float] = None
    net_rtg: Optional[float] = None
    efg_pct: Optional[float] = None
    ts_pct: Optional[float] = None
    fg_pct: Optional[float] = None
    fg2_pct: Optional[float] = None
    fg3_pct: Optional[float] = None
    ft_pct: Optional[float] = None
    fg3a_rate: Optional[float] = None
    ft_rate: Optional[float] = None
    tov_pct: Optional[float] = None
    orb_pct: Optional[float] = None
    drb_pct: Optional[float] = None
    ast_pct: Optional[float] = None
    stl_pct: Optional[float] = None
    blk_pct: Optional[float] = None
    reb: Optional[float] = None
    ast: Optional[float] = None
    stl: Optional[float] = None
    blk: Optional[float] = None
    tov: Optional[float] = None
    season: Optional[int] = None
    team_games: Optional[int] = None


MODELS: dict[str, type[WbbDataset]] = {
    "pbp": Pbp,
    "schedules": Schedules,
    "shots": Shots,
    "team_box": TeamBox,
    "player_box": PlayerBox,
    "rosters": Rosters,
    "player_season_stats": PlayerSeasonStats,
    "player_core": PlayerCore,
    "team_season_stats": TeamSeasonStats,
    "standings": Standings,
    "game_rosters": GameRosters,
    "officials": Officials,
    "rolling_windows": RollingWindows,
    "metric_curves": MetricCurves,
    "percentiles": Percentiles,
}


def polars_schema(dataset: str) -> pl.Schema:
    """The dataset's declared columns and dtypes as a polars Schema."""
    model = MODELS[dataset]
    fields: dict[str, pl.DataType] = {}
    for name, info in model.model_fields.items():
        annotation = info.annotation
        args = getattr(annotation, "__args__", None)
        base = next((a for a in args if a is not type(None)), str) if args else annotation
        dtype = _PL_TYPES.get(base, pl.Utf8)
        # An id declared `int` is Int32, not the generic Int64: ids go through
        # ids.canonicalize_ids at the write boundary, which keys off the column
        # NAME, so the declaration has to key off the same thing or it declares
        # a width the builder never produces. Non-id ints keep Int64 -- nothing
        # canonicalizes them and check_frame's widening tolerance covers them.
        if dtype == pl.Int64 and is_id_column(name) and (dataset, name) not in WIDE_IDS:
            dtype = pl.Int32
        fields[name] = dtype
    return pl.Schema(fields)


def add_declared_columns(dataset: str, frame: pl.DataFrame) -> pl.DataFrame:
    """Append every declared column the frame lacks, as a typed null.

    A builder emits only the keys its payload carried, so a preseason schedule
    (no finished game: no winner or alt-detail fields) shipped without columns
    the model declares, and the published schema changed with the calendar.
    Existing columns are never cast or reordered; datasets without a model
    (the crosswalks) pass through.
    """
    if dataset not in MODELS:
        return frame
    declared = polars_schema(dataset)
    missing = [name for name in declared if name not in frame.columns]
    if not missing:
        return frame
    return frame.with_columns(pl.lit(None, dtype=declared[name]).alias(name) for name in missing)


def check_frame(dataset: str, frame: pl.DataFrame) -> list[str]:
    """Frame-level schema check. Returns problems; empty means it matches.

    Widening is tolerated (a narrow int read back from an older asset is
    losslessly an Int64); narrowing and type changes are not. Ids declare Int32
    now, so an Int64 id column IS flagged -- that is a real finding, not noise:
    it means something bypassed the write boundary.
    """
    declared = polars_schema(dataset)
    widenable = {pl.Int8, pl.Int16, pl.Int32, pl.UInt8, pl.UInt16, pl.UInt32}
    problems: list[str] = []
    for name, dtype in declared.items():
        if name not in frame.columns:
            problems.append(f"{dataset}: missing column {name!r}")
            continue
        actual = frame.schema[name]
        if actual == dtype:
            continue
        if dtype == pl.Int64 and actual in widenable:
            continue
        problems.append(f"{dataset}: {name!r} is {actual}, declared {dtype}")
    return problems
