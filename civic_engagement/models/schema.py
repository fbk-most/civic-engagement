import math
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

# Element, cover and card types are the domain pack's (see domain.py: the
# core checks them against the pack's).
ElementType = str
CoverType = str
CardType = str
CardCategory = str
Source = Literal["baseline", "intervention"]
PlacementType = Literal["point", "polyline", "area"]


class DiscreteElement(BaseModel):
    id: str
    type: ElementType
    geometry: dict[str, Any]
    properties: dict[str, Any] = {}
    source: Source
    intervention_id: str | None = None


class CoverPolygon(BaseModel):
    id: str
    geometry: dict[str, Any]
    cover_type: CoverType
    # The domain's own attributes of the area (a forest stand's species,
    # density, age...); none for most covers.
    properties: dict[str, Any] = Field(default_factory=dict)
    source: Source
    intervention_id: str | None = None


class BaselineScene(BaseModel):
    site_boundary: dict[str, Any]
    elements: list[DiscreteElement]
    covers: list[CoverPolygon]


class Intervention(BaseModel):
    id: str
    card_type: CardType
    geometry: dict[str, Any]
    params: dict[str, Any]
    deleted: bool = False
    enabled: bool = Field(
        default=True,
        description="Off: kept on the scene, but not evaluated (the team's selection); not saved in a scenario",
    )
    created_at: str
    replaces_element_id: str | None = Field(
        default=None,
        description="Set when this plant_tree intervention replants a cut baseline tree, "
        "so its stump is suppressed once this intervention is active",
    )
    planted_year: int = Field(
        default=0,
        description="The `t` the facilitator was viewing when this intervention was created. "
        "Tree growth is computed from `t - planted_year`, not raw `t`, so a tree placed while "
        "viewing +10y doesn't appear already 10 years grown; only relevant for replants, where "
        "it also gates when the new tree appears / the old stump is suppressed.",
    )
    created_by: str | None = Field(default=None, description="The member who placed it, by name as it was then; None without teams")
    updated_by: str | None = Field(default=None, description="The member who last changed its parameters")


class InterventionCreate(BaseModel):
    card_type: CardType
    geometry: dict[str, Any]
    params: dict[str, Any]
    replaces_element_id: str | None = None


class InterventionUpdate(BaseModel):
    params: dict[str, Any]


class InterventionEnabled(BaseModel):
    enabled: bool


# Notes (the needs, in Bologna's words): a title and a text at a point of
# the site, a team's own (see civic_engagement/store/notes.py).

NOTE_TITLE_MAX = 80
NOTE_TEXT_MAX = 2000


def _note_title(title: str | None) -> str | None:
    if title is None:
        return None
    title = title.strip()
    if not title:
        raise ValueError("a title is needed")
    if len(title) > NOTE_TITLE_MAX:
        raise ValueError(f"a title of at most {NOTE_TITLE_MAX} characters")
    return title


def _note_text(text: str | None) -> str | None:
    if text is None:
        return None
    text = text.strip()
    if len(text) > NOTE_TEXT_MAX:
        raise ValueError(f"a text of at most {NOTE_TEXT_MAX} characters")
    return text


def _note_point(geometry: dict[str, Any] | None) -> dict[str, Any] | None:
    if geometry is None:
        return None
    coordinates = geometry.get("coordinates")
    numbers = isinstance(coordinates, list) and len(coordinates) == 2 and all(
        isinstance(c, int | float) and not isinstance(c, bool) and math.isfinite(c) for c in coordinates
    )
    if geometry.get("type") != "Point" or not numbers:
        raise ValueError('a GeoJSON Point: {"type": "Point", "coordinates": [lon, lat]}')
    return {"type": "Point", "coordinates": [float(c) for c in coordinates]}


class Note(BaseModel):
    id: str
    title: str
    text: str = ""
    geometry: dict[str, Any] = Field(description="A GeoJSON Point, within the site")
    created_at: str
    created_by: str | None = Field(default=None, description="The member who wrote it, by name as it was then; None without teams")
    updated_by: str | None = Field(default=None, description="The member who last changed or moved it")


class NoteCreate(BaseModel):
    title: str
    text: str = ""
    geometry: dict[str, Any]

    _title = field_validator("title")(_note_title)
    _text = field_validator("text")(_note_text)
    _point = field_validator("geometry")(_note_point)


class NoteUpdate(BaseModel):
    """What changes: the fields given (a new point moves it)."""

    title: str | None = None
    text: str | None = None
    geometry: dict[str, Any] | None = None

    _title = field_validator("title")(_note_title)
    _text = field_validator("text")(_note_text)
    _point = field_validator("geometry")(_note_point)


class NoteList(BaseModel):
    notes: list[Note]
    revision: str = Field(description="The revision of the team's notes they are (GET /session/revision, `notes`)")


class ParamSpec(BaseModel):
    key: str
    label: str
    label_en: str
    type: Literal["select", "number", "text"]
    default: Any
    options: list[str] | None = None
    min: float | None = None
    max: float | None = None


class ScenarioInfo(BaseModel):
    """A saved scenario, as listed — see civic_engagement/store/scenarios.py."""

    id: str = Field(description="Its file name, a slug of the name; what the load/delete routes take")
    name: str
    saved_at: str | None = Field(default=None, description="ISO 8601, UTC; None for a hand-made file")
    interventions: int = Field(description="How many interventions it holds")
    preset: bool = Field(default=False, description="The site's, shipped with it: every team can load it, none delete it")


class ScenarioSave(BaseModel):
    name: str
    overwrite: bool = Field(default=False, description="Replace a scenario with the same id")


class CardSpec(BaseModel):
    card_type: CardType
    label: str
    label_en: str
    category: CardCategory
    placement_type: PlacementType
    params: list[ParamSpec]


class PhaseSpec(BaseModel):
    """A phase of the process: the changes the server accepts in it (see
    civic_engagement/phases.py), and the views a screen may show."""

    id: str = Field(description="In the API and the URLs: English, lowercase")
    label: str
    label_en: str
    operations: list[str] = Field(default=[], description="What editors may do: among civic_engagement.phases.OPERATIONS")
    views: list[str] = Field(default=[], description="The views' ids; the first is the phase's default")
    closed: bool = Field(
        default=False,
        description="The process is over for the team: its screens show a closing page, nothing else (no operations, no views)",
    )


class ViewSpec(BaseModel):
    """A view: what a screen shows, among the core's panels (see
    civic_engagement/views.py). It only hides: what a member may change is
    the phase's and the role's."""

    id: str = Field(description="In the URL (#view=<id>): English, lowercase")
    label: str
    label_en: str
    panels: list[str] = Field(description="Among civic_engagement.views.PANELS")
    tab: Literal["2d", "3d", "indicators"] = Field(default="2d", description="The tab it opens on: one of its tab.* panels")
    intervention_mode: Literal["hidden", "cards", "simulated"] = Field(
        default="simulated",
        description="How the interventions are shown when the view doesn't offer the switch (no interventionMode panel)",
    )


IndicatorValue = float | dict[str, bool] | dict[str, float] | None
# Indicator values keyed by descriptor id (see IndicatorDescriptor): a number
# (None where it can't be computed), {part: number} for a breakdown,
# {part: bool} for flags.
IndicatorValues = dict[str, IndicatorValue]


class IndicatorGroup(BaseModel):
    """A section of indicators, in display order."""

    id: str
    label: str | None = Field(default=None, description="None: shown without a heading")
    label_en: str | None = None


class IndicatorPart(BaseModel):
    id: str
    label: str
    label_en: str


class IndicatorDescriptor(BaseModel):
    """How to show one indicator: the frontend knows indicators only through
    these, which the domain declares."""

    id: str
    group: str = Field(description="An IndicatorGroup id")
    label: str
    label_en: str
    short_label: str | None = Field(default=None, description="For the key indicators panel; label if None")
    short_label_en: str | None = None
    kind: Literal["number", "breakdown", "flags"]
    unit: str = Field(default="", description="Appended to the value as is (e.g. \" °C\", \"%\")")
    unit_en: str | None = Field(default=None, description="unit if None")
    decimals: int = 0
    better: Literal["higher", "lower"] | None = Field(default=None, description="Which way is an improvement")
    scenario_only: bool = Field(default=False, description="Only meaningful with interventions (e.g. their cost)")
    key: bool = Field(default=False, description="Shown in the key indicators panel")
    chart: bool = Field(default=True, description="Shown in the Indicators tab")
    deferred: bool = Field(
        default=False,
        description="Too slow for the scene: served by GET /indicators/deferred instead (and in the series)",
    )
    parts: list[IndicatorPart] = Field(
        default_factory=list, description="The parts of a breakdown or flags indicator, in display order"
    )


class IndicatorDescriptors(BaseModel):
    groups: list[IndicatorGroup]
    indicators: list[IndicatorDescriptor]


class DeferredIndicators(BaseModel):
    """The deferred indicators at year t, with and without the interventions."""

    t: int
    scenario: IndicatorValues
    baseline: IndicatorValues


class IndicatorSeries(BaseModel):
    years: list[int] = Field(description="Year offsets from now, one per entry of the two series")
    baseline: list[IndicatorValues] = Field(description="Every indicator with no interventions, per year")
    scenario: list[IndicatorValues] = Field(description="Every indicator with the session's interventions, per year")


class FieldGrid(BaseModel):
    """Where a field's cells are: in the 3D view's local frame (metres east
    and north of the anchor, see frontend/src/three/geo.ts), cell (i, j)
    spans x0 + i*cell_m .. x0 + (i+1)*cell_m east, y0 + j*cell_m ..
    y0 + (j+1)*cell_m north."""

    anchor_lng: float
    anchor_lat: float
    x0: float
    y0: float
    nx: int
    ny: int
    cell_m: float


class TerrainGrid(BaseModel):
    """The ground's height on a regular grid of points, in the 3D view's
    local frame (see local_frame.py): point (col, row) is at x = x0 +
    col * cell_m metres east of the anchor and z = z0 + row * cell_m metres
    *south* of it, as the frontend's frame has it. Heights are relative to
    the lowest point (`base_elevation_m` above sea level), quantized to
    `height_scale_m`: little-endian uint16, row-major, base64."""

    anchor_lng: float
    anchor_lat: float
    x0: float
    z0: float
    cols: int = Field(gt=1)
    rows: int = Field(gt=1)
    cell_m: float = Field(gt=0)
    base_elevation_m: float
    height_scale_m: float = Field(gt=0)
    heights: str


class SiteAsset(BaseModel):
    """A file the frontend loads apart from the scene (the terrain grid,
    say): heavier than the scene, and unchanged by the interventions."""

    key: str = Field(description="What it is, e.g. \"terrain_grid\"; also its endpoint, /api/site-assets/<key>.")
    format: str = Field(description="e.g. json, geojson, png.")
    bytes: int = Field(description="Its size on disk.")
    version: str = Field(description="Changes when the file does, for caching.")
    metadata: dict[str, Any] = Field(default_factory=dict)


class SiteAssets(BaseModel):
    site_id: str
    assets: list[SiteAsset]


class SceneResponse(BaseModel):
    site_id: str = Field(description="Which site this is (its key in the pack's sites), e.g. for naming exports.")
    site_name: str = Field(default="", description="The site's display name, e.g. \"Piazza Dante, Utopia\".")
    site_boundary: dict[str, Any]
    boundary_status: str = Field(
        description="\"surveyed\": site_boundary is real digitized/sourced data. \"provisional\": a "
        "placeholder (e.g. a plain circle) standing in until real data is digitized — see "
        "config.py's SiteConfig.boundary_status. The frontend only draws the boundary outline "
        "on the map for a surveyed site, since a provisional one isn't a real shape to show."
    )
    elements: list[DiscreteElement]
    covers: list[CoverPolygon]
    t: int = Field(description="Years offset from now (0, 5, or 10)")
    indicators: IndicatorValues = Field(description="Every indicator but the deferred ones")
    baseline_indicators: IndicatorValues = Field(
        description="Same indicators computed with zero interventions, for contribution comparison"
    )
    interventions: list[Intervention] = Field(
        description="Active (non-deleted) interventions, so the frontend can render one card per "
        "placed intervention without a second round trip"
    )
    revision: str = Field(
        default="",
        description="The session's revision this scene was computed from (see GET /session/revision): "
        "a window compares the two to tell whether another window changed the session.",
    )


# Access: teams, members and PINs (see civic_engagement/access.py).

Role = Literal["editor", "viewer"]


class TeamInfo(BaseModel):
    id: str
    name: str


class MemberInfo(BaseModel):
    id: str
    name: str
    role: Role


class AuthInfo(BaseModel):
    mechanism: Literal["open", "pin"] = Field(description="open: no login, one team, everyone an editor; pin: a PIN per member")
    example: str | None = Field(default=None, description="With pin: an example of the format, the login field's hint")


class PinLogin(BaseModel):
    pin: str


class Me(BaseModel):
    """Who a request is: its team, member and role."""

    team: TeamInfo
    member: MemberInfo | None = Field(default=None, description="None with the open mechanism")
    role: Role
    phase: str | None = Field(default=None, description="The team's phase; None: nothing blocked")
    operations: list[str] = Field(default=[], description="What this member may change now: none for viewers")
    views: list[str] = Field(
        default=[], description="The views of the team's phase, its default first (views.py); none: no phase, or one without"
    )
    closed: bool = Field(default=False, description="The team's phase is a closed one: the screens show only a closing page")


class LoginResponse(Me):
    token: str = Field(description="Sent back on every call: Authorization: Bearer <token>")


class TeamCreate(BaseModel):
    name: str
    from_scenario: str | None = Field(default=None, description="Its starting scene: a site preset, or a scenario of `from_team`")
    from_team: str | None = None


class TeamRename(BaseModel):
    name: str


class MemberCreate(BaseModel):
    name: str = Field(default="", description="An editor's name, shown on the cards they place; for the viewers, optional")
    role: Role


class TeamScene(BaseModel):
    """The scene a team gets: a scenario (a site preset, or one of `team`'s), or none."""

    scenario: str | None = None
    team: str | None = None


class ThrottleReset(BaseModel):
    """Whose wrong PINs to forget: an IP's, or (none) everyone's."""

    ip: str | None = None


class PhaseSet(BaseModel):
    phase: str


class Rehearsal(BaseModel):
    """For the rehearsal page (api/routes_rehearsal.py): the pack's phases
    and views, which a member can't ask the admin routes for."""

    phases: list[PhaseSpec]
    views: list[ViewSpec]
    can_set_phase: bool = Field(description="Whether this member may move the team's phase: an editor")


class AdminMember(MemberInfo):
    pin_version: int
    pin: str | None = Field(
        default=None,
        description="The PIN, in clear: in the answer that made it, and in GET /admin/teams/{team}/pins"
        " (None there if it can't be read: a member from before sealed PINs)",
    )


class AdminTeam(TeamInfo):
    created_at: str
    members: list[AdminMember]
    interventions: int = Field(default=0, description="Cards in its scene")
    phase: str | None = Field(default=None, description="None if the pack has no phases")
