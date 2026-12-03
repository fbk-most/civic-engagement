import type * as THREE from "three";
import type { CoverPolygon, DiscreteElement } from "../api/types";
import type { GeoAnchor } from "./geo";
import type { MaterialLibrary } from "./materials";
import type { Terrain } from "./terrain";
import type { SeasonState, SunPosition } from "./sun";

/** One part of the 3D scene (the water, the pack's furniture or
 * streetlights...), with what it needs to follow the sun and the camera —
 * which the viewer calls, without knowing what the part is. */
export interface ScenePart {
  object: THREE.Object3D;
  /** The pack's overlay it belongs to (FrontendPack.scene3d.overlays):
   * hidden while that is off, whatever the part does with its object. */
  overlay?: string;
  /** After the build and on every sun change. */
  setSun?: (sun: SunPosition, materials: MaterialLibrary) => void;
  /** After the build and on every change of the date or hour shown. */
  setSeason?: (season: SeasonState) => void;
  /** Every frame. */
  frame?: (camera: THREE.Camera, elapsedS: number) => void;
  /** After the build and when the camera has moved or turned enough — at
   * most twice a second (see Viewer.tsx's `updateShadowCasters`). */
  cameraMoved?: (camera: THREE.Camera) => void;
  /** Frees what disposing the object's geometries doesn't (see
   * SceneBuilder.ts's `disposeGroup`). */
  dispose?: () => void;
}

export interface PartInputs {
  elements: DiscreteElement[];
  covers: CoverPolygon[];
  anchor: GeoAnchor;
  materials: MaterialLibrary;
  /** The ground things stand on (flat on a flat site). */
  terrain: Terrain;
  /** The scene's life figures, the pack's own (SceneResponse.life). */
  life: Record<string, unknown> | null;
}

/** Builds a part of the scene: the pack's own (`FrontendPack.scene3d`). */
export type PartBuilder = (inputs: PartInputs) => ScenePart | Promise<ScenePart>;
