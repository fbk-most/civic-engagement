import type { CSSProperties } from "react";
import type { MapElementLayer } from "./map/layers";
import type { Surface } from "./three/materials";
import type { TreeSource } from "./three/builders/forest";
import type { PartBuilder } from "./three/parts";
import type { GroundSeason } from "./three/snow";
import type { SunSetting } from "./three/sun";
import type { IconShape } from "./ui/cardIconShapes";

/** The frontend side of a domain pack (see civic_engagement/domain.py for
 * the backend's): what the core's interface needs from the domain. Each
 * pack's app passes its own to `startApp`, which registers it before
 * anything renders; modules outside React read it with `activePack()`. */
/** A layer of the pack's parts in the 3D view (FrontendPack.scene3d.overlays). */
export interface SceneOverlay {
  id: string;
  label: Pair;
  title?: Pair;
  on?: boolean;
}

export interface FrontendPack {
  id: string;
  /** The app's name, e.g. in the window title. */
  title: string;
  /** The features still urban-in-core (see the README), which a domain
   * without them turns off: the felt-temperature field (served by the
   * pack's /api/thermal-field) and the 3D view's people, dogs and traffic. */
  features: { thermal: boolean; life: boolean };
  /** The cards' categories, in the card palette's order. The colour is the
   * category's identity across the palette, the placed-intervention list,
   * the map markers and the 3D placards. */
  cardCategories: { id: string; label: Pair; color: string }[];
  /** Each card's icon, on a 24x24 grid (see ui/cardIconShapes.ts). */
  cardIcons: Record<string, IconShape[]>;
  /** The cover types' names and colours (on the map, and in the space use
   * chart, which stacks them in this order). */
  coverTypes: Record<string, { label: Pair; color: string }>;
  labels: {
    /** The values of the cards' select parameters, by parameter key. */
    options: Record<string, Record<string, Pair>>;
    /** Tree species and age classes, for the tree identity card. */
    species: Record<string, Pair>;
    ageClasses: Record<string, Pair>;
  };
  map: {
    /** The elements' layers on the 2D map, in drawing order, above the
     * covers and below the intervention markers (see map/layers.ts). */
    layers: MapElementLayer[];
    legend: { label: Pair; swatch: CSSProperties }[];
  };
  scene3d: {
    /** How each cover type and path material looks (see three/materials.ts);
     * a default paving otherwise. */
    coverSurfaces: Record<string, Surface>;
    pathSurfaces: Record<string, Surface>;
    /** Element types drawn as flat ribbons along their lines, by their
     * `width` and `material` (see three/builders/paths.ts). */
    ribbonTypes: string[];
    /** The bare ground, on a site with terrain (see three/terrain.ts),
     * where no cover is; a default grass otherwise. */
    terrainSurface?: Surface;
    /** On a site with terrain, paint the covers onto it (one texture, soft
     * edges, no triangles of their own) rather than lay them on it as meshes
     * (sharp edges, as many triangles as the terrain): for large covers, a
     * valley's forest and meadows; not a square's paving. See
     * three/builders/coverPaint.ts. */
    paintCovers?: boolean;
    /** Draw with a reversed depth buffer rather than a logarithmic one
     * (see three/Viewer.tsx): far faster where much is hidden behind nearer
     * things — a forest. Not yet with water: its reflection
     * (three's Water.js) assumes the usual depth. */
    reversedDepth?: boolean;
    /** Grows a forest from the covers (the rural pack's stands): trees by
     * the thousand, drawn plainly (see three/builders/forest.ts), beside the
     * scene's own trees, which are elements. */
    treeSource?: TreeSource;
    /** The ground on a date (and hour): where the snow lies, how the
     * seasonal covers look. `life` is the scene's (SceneResponse.life).
     * Asked on every change of the date shown, so cheap. None: no snow, the
     * covers as painted. See three/snow.ts. */
    season?: (when: SunSetting, life: Record<string, unknown> | null) => GroundSeason;
    /** Up to three painted cover types whose colour the date changes
     * (`GroundSeason.coverTints`): a meadow green, mown, dry. */
    seasonalCovers?: string[];
    /** How bright the night is, the ambient floor once the sun has set
     * (see three/Lighting.ts): a valley seen from far needs more than a
     * square under its streetlights. The core's default otherwise. */
    nightLight?: number;
    /** Layers of the pack's parts the viewer can show or hide, each a
     * button in the 3D view (a part says which is its: `ScenePart.overlay`).
     * `on`: shown at first (default true). */
    overlays?: SceneOverlay[];
    /** Cover types drawn as animated water rather than flat ground. */
    waterCoverTypes: string[];
    /** The pack's own parts of the scene, built after the core's ground,
     * ribbons, buildings and trees, before the water. */
    parts: PartBuilder[];
  };
}

/** A text in Italian and English (see i18n/lang.ts's `tr`). */
export type Pair = [it: string, en: string];

let pack: FrontendPack | null = null;

export function registerPack(next: FrontendPack): void {
  if (pack !== null && pack !== next) throw new Error(`A frontend pack (${pack.id}) is already registered`);
  pack = next;
}

export function activePack(): FrontendPack {
  if (pack === null) throw new Error("No frontend pack registered: start the app with startApp(pack)");
  return pack;
}
