from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

# Element, cover and card types are the domain pack's (see domain.py: the
# core checks them against the pack's).
ElementType = str
CoverType = str
CardType = str
CardCategory = str
Source = Literal["baseline", "intervention"]
# Drawn on the map ("point", "polyline", "area"), picked among the
# baseline's buildings ("building"), or without a place, a policy ("none").
PlacementType = Literal["point", "polyline", "area", "building", "none"]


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
    geometry: dict[str, Any] | None = Field(
        description="Where it is (WGS84 GeoJSON): the buildings' footprints for a card on buildings; "
        "None for a card without a place"
    )
    element_ids: list[str] | None = Field(default=None, description="The buildings a card on buildings picked")
    params: dict[str, Any]
    deleted: bool = False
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
    geometry: dict[str, Any] | None = Field(
        default=None, description="As drawn; ignored for a card on buildings (their footprints) or without a place"
    )
    element_ids: list[str] | None = Field(default=None, description="For a card on buildings: the buildings picked")
    params: dict[str, Any]
    replaces_element_id: str | None = None


class InterventionUpdate(BaseModel):
    params: dict[str, Any]


class ParamSpec(BaseModel):
    key: str
    label: str
    label_en: str
    type: Literal["select", "number", "text"]
    default: Any
    options: list[str] | None = None
    min: float | None = None
    max: float | None = None


class BuildingChoice(BaseModel):
    """A building, as a card on buildings sees it (DomainPack.building_choices)."""

    pickable: bool = Field(description="Whether the card can take it")
    label: str = Field(default="", description="What the building is, shown on hovering it while picking")
    label_en: str = ""


class BuildingChoices(BaseModel):
    buildings: dict[str, BuildingChoice] | None = Field(
        description="The site's buildings by id, as the card sees them; None if the pack says nothing "
        "(every building of the site can be picked)"
    )


class UncontrollableValue(BaseModel):
    id: str
    label: str
    label_en: str


class UncontrollableSpec(BaseModel):
    """What a scenario assumes but nobody at the table decides (the climate,
    a market): the pack's, like its cards (see domain.py). A scenario takes
    one of its values; "as is" is evaluated under the same ones, so that a
    comparison shows the decisions alone."""

    id: str
    label: str
    label_en: str
    values: list[UncontrollableValue]
    default: str = Field(description="The value of a scenario that doesn't choose one: one of `values`")

    @model_validator(mode="after")
    def _default_among_values(self) -> "UncontrollableSpec":
        if self.default not in {v.id for v in self.values}:
            raise ValueError(f"{self.id}: default {self.default!r} not among its values")
        return self


# Uncontrollable id -> the id of one of its values.
Uncontrollables = dict[str, str]


class UncontrollablesUpdate(BaseModel):
    values: Uncontrollables = Field(description="Every uncontrollable's value; those left out take their defaults")


class ScenarioInfo(BaseModel):
    """A saved scenario, as listed — see civic_engagement/store/scenarios.py."""

    id: str = Field(description="Its file name, a slug of the name; what the load/delete routes take")
    name: str
    saved_at: str | None = Field(default=None, description="ISO 8601, UTC; None for a hand-made file")
    interventions: int = Field(description="How many interventions it holds")
    preset: bool = Field(default=False, description="The site's, shipped with it: every team can load it, none delete it")
    uncontrollables: Uncontrollables = Field(
        default_factory=dict, description="As saved (none with a pack that declares none, or in an older file)"
    )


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
    single: bool = Field(
        default=False, description="At most one in a scenario (a policy, say): placing it again edits the one there"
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
    uncontrollables: Uncontrollables = Field(default_factory=dict, description="Both series', as in SceneResponse")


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


class AsIsCovers(BaseModel):
    """How the current situation's covers differ from the scenario's own
    baseline covers (those with source "baseline"), when the pack's model
    changes them (meadows turning to scrub, say): the frontend starts from
    the scenario's, drops `removed` and the ids in `changed`, and adds
    `changed`."""

    changed: list[CoverPolygon] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)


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
    life: dict[str, Any] | None = Field(
        default=None,
        description="What the 3D view's life layer reads at year t (DomainPack.life): the pack's own "
        "figures, by month say, which its frontend reads; None if the pack has none",
    )
    baseline_life: dict[str, Any] | None = Field(
        default=None,
        description="The same figures for the current situation (no interventions, the same "
        "uncontrollables), which the views show in it; None with no interventions (then `life`)",
    )
    baseline_covers: AsIsCovers | None = Field(
        default=None,
        description="How the current situation's covers differ from the scenario's baseline ones; "
        "None when they don't (with no interventions, or a model that doesn't change covers)",
    )
    summaries: dict[str, tuple[str, str]] = Field(
        default_factory=dict,
        description="What each placed card took or does, in Italian and English, by intervention id: "
        "the pack's (DomainPack.intervention_summary), for the cards it says something of",
    )
    uncontrollables: Uncontrollables = Field(
        default_factory=dict,
        description="Every uncontrollable's value, the scene's and its baseline's (see UncontrollableSpec); "
        "none with a pack that declares none",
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


class AdminMember(MemberInfo):
    pin_version: int
    pin: str | None = Field(default=None, description="The PIN, in clear: only in the answer that made it")


class AdminTeam(TeamInfo):
    created_at: str
    members: list[AdminMember]
    interventions: int = Field(default=0, description="Cards in its scene")
