"""Shared helper for building the resolved scene, used by both the scene and
intervention routes (interventions endpoints return the freshly resolved
scene directly, saving the frontend a second round trip).

Each scenario — the baseline plus one set of interventions — is evaluated
once by the domain pack for the whole horizon (see domain.py); moving the
year slider only reads another year of the same evaluation. The "as is"
scenario (no interventions) is evaluated once per site, and paired with the
current one here: the pack knows nothing about baselines.

Reads the registered pack when imported (see domain.py).
"""

import json
import os
import threading
from collections import OrderedDict
from functools import lru_cache
from typing import Any

from fastapi import HTTPException

from civic_engagement.config import SITE, release_memory
from civic_engagement.domain import active_pack
from civic_engagement.models.schema import (
    BaselineScene,
    DeferredIndicators,
    IndicatorDescriptors,
    IndicatorSeries,
    Intervention,
    ScenarioInfo,
    SceneResponse,
)
from civic_engagement.store.scenarios import ScenarioError, compared_scenario, library
from civic_engagement.store.state import DEFAULT_TEAM, enabled, store

# The scenario horizon: t is any integer year offset in this range, not just
# a handful of preset points.
MIN_T = 0
MAX_T = active_pack().horizon_years


def validated_t(t: int) -> int:
    """`t`, or a 422 if it's outside the horizon."""
    if not MIN_T <= t <= MAX_T:
        raise HTTPException(status_code=422, detail=f"t must be between {MIN_T} and {MAX_T}")
    return t


@lru_cache(maxsize=1)
def load_baseline() -> BaselineScene:
    with open(SITE.baseline_json_path) as f:
        baseline = BaselineScene(**json.load(f))
    pack = active_pack()
    unknown = {e.type for e in baseline.elements} - pack.element_types
    unknown |= {c.cover_type for c in baseline.covers} - pack.cover_types
    if unknown:
        raise ValueError(f"{SITE.baseline_json_path}: types the {pack.id!r} pack doesn't know: {sorted(unknown)}")
    return baseline


def _evaluate(interventions: list[Intervention]) -> Any:
    try:
        return active_pack().evaluate(load_baseline(), interventions)
    finally:
        release_memory()


@lru_cache(maxsize=1)
def _as_is() -> Any:
    return _evaluate([])


# The evaluations of the last intervention sets asked about, the least
# recently used dropped first: one per team at least, so that teams with
# different scenes don't re-evaluate each other's at every request. Moving
# the year slider doesn't change the interventions, so it never misses; an
# edit does, and re-evaluates.
# A team comparing keeps two (each about 0.6 MiB, 1.3 s to make): 32 leaves
# room for five teams comparing, and their edits.
EVALUATIONS = int(os.environ.get("CIVIC_ENGAGEMENT_EVALUATIONS", "32"))
_scenario_cache: OrderedDict[str, Any] = OrderedDict()
_cache_lock = threading.Lock()


def interventions_key(interventions: list[Intervention]) -> str:
    """Identifies a set of interventions, for caching what depends on it: the
    ones turned on only. Their authors don't change what they evaluate to."""
    return json.dumps(
        [i.model_dump(mode="json", exclude={"created_by", "updated_by", "enabled"}) for i in enabled(interventions)],
        sort_keys=True,
    )


def evaluation(interventions: list[Intervention]) -> Any:
    """The pack's evaluation of the scenario with these interventions (those
    turned off left out: the pack never sees them)."""
    interventions = enabled(interventions)
    if not interventions:
        return _as_is()
    key = interventions_key(interventions)
    with _cache_lock:
        evaluated = _scenario_cache.get(key)
        if evaluated is not None:
            _scenario_cache.move_to_end(key)
            return evaluated
    # Outside the lock: two teams' evaluations run side by side (the same
    # one asked twice at once is evaluated twice, rarely).
    evaluated = _evaluate(interventions)
    with _cache_lock:
        _scenario_cache[key] = evaluated
        while len(_scenario_cache) > EVALUATIONS:
            _scenario_cache.popitem(last=False)
    return evaluated


def indicator_descriptors() -> IndicatorDescriptors:
    return active_pack().indicators


# The `scenario` that stands for the site as it is, with no cards: to
# compare a scenario with it. Never a saved scenario's id (`scenario_id`
# makes no underscores), so it can't be saved, loaded or deleted.
AS_IS_SCENARIO = "_as_is"


def scene_interventions(team: str = DEFAULT_TEAM, scenario: str | None = None) -> list[Intervention]:
    """The cards of the scene asked about: the team's current one (every
    card, those turned off too), or with `scenario` one of its saved
    scenarios or the site's presets, as saved (all on) — to compare, not
    load — or none (`AS_IS_SCENARIO`). 404 if there's no such scenario, 422
    if it can't be read."""
    if scenario is None:
        return store.list_interventions(team)
    if scenario == AS_IS_SCENARIO:
        return []
    return _saved_scene(team, scenario)[1]


def _saved_scene(team: str, scenario: str) -> tuple[ScenarioInfo, list[Intervention]]:
    try:
        return compared_scenario(scenario, *library(team))
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=f"Scenario {scenario} not found") from error
    except ScenarioError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def current_scene(t: int = 0, team: str = DEFAULT_TEAM, scenario: str | None = None) -> SceneResponse:
    """The scene at year t: the team's current one, or with `scenario` a
    saved scenario's (see `scene_interventions`)."""
    pack = active_pack()
    baseline = load_baseline()
    if scenario is None:
        # Read before the interventions: a change landing in between makes
        # the window refresh once more, never miss it.
        revision = store.revision(team)
        interventions = store.list_interventions(team)
    elif scenario == AS_IS_SCENARIO:
        interventions, revision = [], "as-is"
    else:
        # Not the session's: a saved scenario changes only when saved again.
        info, interventions = _saved_scene(team, scenario)
        revision = f"scenario-{info.id}-{info.saved_at or ''}"
    scenario = evaluation(enabled(interventions))
    elements, covers = pack.assemble(scenario, t)

    return SceneResponse(
        site_id=SITE.site_id,
        site_name=SITE.name,
        site_boundary=baseline.site_boundary,
        boundary_status=SITE.boundary_status,
        elements=elements,
        covers=covers,
        t=t,
        # The deferred indicators come apart (see `deferred_indicators`):
        # the rest of the scene needn't wait for them.
        indicators=pack.indicator_values(scenario, t),
        baseline_indicators=pack.indicator_values(_as_is(), t),
        # Every card, those turned off too (with their flag).
        interventions=interventions,
        revision=revision,
    )


def deferred_indicators(t: int, team: str = DEFAULT_TEAM, scenario: str | None = None) -> DeferredIndicators:
    """The deferred indicators at year t, with and without the team's
    interventions (those turned on; a saved scenario's with `scenario`)."""
    pack = active_pack()
    return DeferredIndicators(
        t=t,
        scenario=pack.deferred_values(enabled(scene_interventions(team, scenario)), t),
        baseline=pack.deferred_values([], t),
    )


def indicator_series(team: str = DEFAULT_TEAM, scenario: str | None = None) -> IndicatorSeries:
    """Every indicator for every year of the horizon, with and without the
    team's interventions (those turned on; a saved scenario's with
    `scenario`) — the "Indicatori" tab's time series."""
    pack = active_pack()
    interventions = enabled(scene_interventions(team, scenario))
    scenario = evaluation(interventions)
    years = list(range(MIN_T, MAX_T + 1))
    baseline_deferred = pack.deferred_series([], years)
    scenario_deferred = pack.deferred_series(interventions, years)
    return IndicatorSeries(
        years=years,
        baseline=[{**pack.indicator_values(_as_is(), t), **baseline_deferred[t]} for t in years],
        scenario=[{**pack.indicator_values(scenario, t), **scenario_deferred[t]} for t in years],
    )
