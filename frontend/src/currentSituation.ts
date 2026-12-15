import type { CoverPolygon, DiscreteElement, SceneResponse } from "./api/types";

// The current situation ("Situazione attuale") of a scene: no interventions,
// the same year and uncontrollables. Its elements and covers are the
// scenario's baseline ones, except the covers the pack's model changes
// (`baseline_covers`); its life figures are its own (`baseline_life`).

export function currentElements(scene: SceneResponse): DiscreteElement[] {
  return scene.elements.filter((element) => element.source === "baseline");
}

export function currentCovers(scene: SceneResponse): CoverPolygon[] {
  const own = scene.covers.filter((cover) => cover.source === "baseline");
  const diff = scene.baseline_covers;
  if (!diff) return own;
  const replaced = new Set([...diff.removed, ...diff.changed.map((cover) => cover.id)]);
  return [...own.filter((cover) => !replaced.has(cover.id)), ...diff.changed];
}

export function currentLife(scene: SceneResponse): Record<string, unknown> | null {
  return scene.baseline_life ?? scene.life ?? null;
}
