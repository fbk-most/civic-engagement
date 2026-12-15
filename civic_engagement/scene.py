"""Shared helper for building the resolved scene, used by both the scene and
intervention routes (interventions endpoints return the freshly resolved
scene directly, saving the frontend a second round trip).

Each scenario — the baseline plus one set of interventions, under one value
of each of the pack's uncontrollables — is evaluated once by the domain pack
for the whole horizon (see domain.py); moving the year slider only reads
another year of the same evaluation. The "as is" scenario (no
interventions) is evaluated under the same uncontrollables as the team's,
once for each setting of them, and paired with the current one here: the
pack knows nothing about baselines.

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
    AsIsCovers,
    BaselineScene,
    CoverPolygon,
    DeferredIndicators,
    IndicatorDescriptors,
    IndicatorSeries,
    Intervention,
    SceneResponse,
    Uncontrollables,
)
from civic_engagement.store.state import DEFAULT_TEAM, store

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


def _evaluate(interventions: list[Intervention], uncontrollables: Uncontrollables) -> Any:
    pack = active_pack()
    try:
        if pack.uncontrollables:
            return pack.evaluate(load_baseline(), interventions, uncontrollables=uncontrollables)  # type: ignore[call-arg]
        return pack.evaluate(load_baseline(), interventions)
    finally:
        release_memory()


# The evaluations of the last scenarios asked about, the least recently used
# dropped first: one per team at least, so that teams with different scenes
# don't re-evaluate each other's at every request. Moving the year slider
# doesn't change the scenario, so it never misses; an edit does, and
# re-evaluates.
EVALUATIONS = int(os.environ.get("CIVIC_ENGAGEMENT_EVALUATIONS", "8"))
_scenario_cache: OrderedDict[str, Any] = OrderedDict()
_cache_lock = threading.Lock()


# "As is" apart, under the last settings of the uncontrollables asked about:
# every team compares with it, so the teams' scenarios mustn't push it out.
# Fewer than those: teams mostly share a setting, and a pack's evaluation
# can be large. A pack without uncontrollables has one.
AS_IS_EVALUATIONS = 3


def _as_is(uncontrollables: Uncontrollables | None = None) -> Any:
    """"As is" under these uncontrollables (those left out, or None, at
    their defaults)."""
    return _as_is_under(json.dumps(active_pack().settled(uncontrollables or {}), sort_keys=True))


@lru_cache(maxsize=AS_IS_EVALUATIONS)
def _as_is_under(settled: str) -> Any:
    return _evaluate([], json.loads(settled))


def interventions_key(interventions: list[Intervention]) -> str:
    """Identifies a set of interventions, for caching what depends on it.
    Their authors don't change what they evaluate to."""
    return json.dumps(
        [i.model_dump(mode="json", exclude={"created_by", "updated_by"}) for i in interventions], sort_keys=True
    )


def session_uncontrollables(team: str = DEFAULT_TEAM) -> Uncontrollables:
    """Every uncontrollable's value in the team's scenario."""
    return active_pack().settled(store.uncontrollables(team))


def evaluation(interventions: list[Intervention], uncontrollables: Uncontrollables | None = None) -> Any:
    """The pack's evaluation of the scenario with these interventions, under
    these uncontrollables (every one's value: `session_uncontrollables`;
    None, the defaults)."""
    if uncontrollables is None:
        uncontrollables = active_pack().settled({})
    if not interventions:
        return _as_is(uncontrollables)
    key = json.dumps([interventions_key(interventions), uncontrollables], sort_keys=True)
    with _cache_lock:
        evaluated = _scenario_cache.get(key)
        if evaluated is not None:
            _scenario_cache.move_to_end(key)
            return evaluated
    # Outside the lock: two teams' evaluations run side by side (the same
    # one asked twice at once is evaluated twice, rarely).
    evaluated = _evaluate(interventions, uncontrollables)
    with _cache_lock:
        _scenario_cache[key] = evaluated
        while len(_scenario_cache) > EVALUATIONS:
            _scenario_cache.popitem(last=False)
    return evaluated


def indicator_descriptors() -> IndicatorDescriptors:
    return active_pack().indicators


def as_is_covers(scenario: list[CoverPolygon], as_is: list[CoverPolygon]) -> AsIsCovers | None:
    """How the current situation's covers (`as_is`) differ from the
    scenario's baseline ones, by id; None if they don't."""
    own = {c.id: c for c in scenario if c.source == "baseline"}
    theirs = {c.id: c for c in as_is if c.source == "baseline"}
    changed = [c for id_, c in theirs.items() if own.get(id_) != c]
    removed = [id_ for id_ in own if id_ not in theirs]
    return AsIsCovers(changed=changed, removed=removed) if changed or removed else None


def current_scene(t: int = 0, team: str = DEFAULT_TEAM) -> SceneResponse:
    pack = active_pack()
    baseline = load_baseline()
    # Read before the interventions: a change landing in between makes the
    # window refresh once more, never miss it.
    revision = store.revision(team)
    interventions = store.list_interventions(team)
    uncontrollables = session_uncontrollables(team)
    scenario = evaluation(interventions, uncontrollables)
    elements, covers = pack.assemble(scenario, t)
    as_is = evaluation([], uncontrollables)
    baseline_life = baseline_covers = None
    if interventions:
        baseline_life = pack.life(as_is, t)
        baseline_covers = as_is_covers(covers, pack.assemble(as_is, t)[1])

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
        baseline_indicators=pack.indicator_values(as_is, t),
        interventions=interventions,
        summaries={iv.id: summary for iv in interventions if (summary := pack.intervention_summary(iv))},
        life=pack.life(scenario, t),
        baseline_life=baseline_life,
        baseline_covers=baseline_covers,
        uncontrollables=uncontrollables,
        revision=revision,
    )


def deferred_indicators(t: int, team: str = DEFAULT_TEAM) -> DeferredIndicators:
    """The deferred indicators at year t, with and without the team's
    interventions. Not under the uncontrollables (see TODO.md)."""
    pack = active_pack()
    return DeferredIndicators(
        t=t,
        scenario=pack.deferred_values(store.list_interventions(team), t),
        baseline=pack.deferred_values([], t),
    )


def indicator_series(team: str = DEFAULT_TEAM) -> IndicatorSeries:
    """Every indicator for every year of the horizon, with and without the
    team's interventions — the "Indicatori" tab's time series."""
    pack = active_pack()
    interventions = store.list_interventions(team)
    uncontrollables = session_uncontrollables(team)
    scenario = evaluation(interventions, uncontrollables)
    as_is = evaluation([], uncontrollables)
    years = list(range(MIN_T, MAX_T + 1))
    baseline_deferred = pack.deferred_series([], years)
    scenario_deferred = pack.deferred_series(interventions, years)
    return IndicatorSeries(
        years=years,
        baseline=[{**pack.indicator_values(as_is, t), **baseline_deferred[t]} for t in years],
        scenario=[{**pack.indicator_values(scenario, t), **scenario_deferred[t]} for t in years],
        uncontrollables=uncontrollables,
    )
