/** The covers painted onto the terrain, instead of laid on it as meshes
 * (`FrontendPack.scene3d.paintCovers`): one texture over the terrain grid,
 * each cover filled with its surface colour, later covers over earlier
 * ones (the same precedence as the meshes and the space use indicator).
 * Cut along the grid, the meshes cost about as many triangles as the
 * terrain itself on a valley site; painted, none. The edges are soft, a
 * pixel or so — fine for a forest's edge, not for a square's paving, which
 * is why it's the pack's choice.
 */

import * as THREE from "three";
import type { CoverPolygon } from "../../api/types";
import { activePack } from "../../pack";
import { polygonRings, toLocal, type GeoAnchor } from "../geo";
import type { LocalGrid } from "../terrain";

/** Metres per pixel, at best; coarser on a site too large for MAX_PIXELS. */
const METRES_PER_PIXEL = 2;
const MAX_PIXELS = 4096;

export interface CoverPaint {
  texture: THREE.Texture;
  /** Where each of the pack's seasonal cover types shows (see
   * FrontendPack.scene3d.seasonalCovers): the first in red, the second in
   * green, the third in blue; null without any. */
  seasonMask: THREE.Texture | null;
  /** Those types, in the mask's channels' order. */
  seasonal: string[];
  /** The local-frame x, z of the texture's (0, 0) corner, and its size in
   * metres: u runs east, v south. */
  origin: [number, number];
  size: [number, number];
}

/** Null where there's no 2D canvas to paint on (not in a browser).
 * `colorOf` gives a cover type's colour (null to leave it out), and
 * `background` the bare ground's; `seasonal`, up to three cover types the
 * date tints (see `CoverPaint.seasonMask`). */
export function paintCovers(
  covers: CoverPolygon[],
  anchor: GeoAnchor,
  grid: LocalGrid,
  colorOf: (coverType: string) => THREE.Color | null,
  background: THREE.Color,
  seasonal: string[] = []
): CoverPaint | null {
  const width = (grid.cols - 1) * grid.cellM;
  const height = (grid.rows - 1) * grid.cellM;
  const metresPerPixel = Math.max(METRES_PER_PIXEL, Math.max(width, height) / MAX_PIXELS);
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(width / metresPerPixel);
  canvas.height = Math.ceil(height / metresPerPixel);
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;

  // The mask, painted with every cover in the same order, so that a cover
  // over a seasonal one hides it there too.
  const channels = seasonal.slice(0, 3);
  const maskCanvas = channels.length ? document.createElement("canvas") : null;
  const mask = maskCanvas?.getContext("2d") ?? null;
  if (maskCanvas && mask) {
    maskCanvas.width = canvas.width;
    maskCanvas.height = canvas.height;
    mask.fillStyle = "#000000";
    mask.fillRect(0, 0, canvas.width, canvas.height);
  }
  const maskColors = ["#ff0000", "#00ff00", "#0000ff"];

  const water = new Set(activePack().scene3d.waterCoverTypes);
  ctx.fillStyle = `#${background.getHexString()}`;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  for (const cover of covers) {
    // Ponds are drawn by builders/water.ts.
    if (water.has(cover.cover_type)) continue;
    const color = colorOf(cover.cover_type);
    if (!color) continue;
    ctx.fillStyle = `#${color.getHexString()}`;
    fillCover(ctx, cover, anchor, grid, metresPerPixel);
    if (mask) {
      const channel = channels.indexOf(cover.cover_type);
      mask.fillStyle = channel >= 0 ? maskColors[channel] : "#000000";
      fillCover(mask, cover, anchor, grid, metresPerPixel);
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  // Rows run south, as the local frame's z.
  texture.flipY = false;
  texture.anisotropy = 8;
  let seasonMask: THREE.Texture | null = null;
  if (maskCanvas && mask) {
    seasonMask = new THREE.CanvasTexture(maskCanvas);
    seasonMask.flipY = false;
  }
  return {
    texture,
    seasonMask,
    seasonal: seasonMask ? channels : [],
    origin: [grid.x0, grid.z0],
    size: [canvas.width * metresPerPixel, canvas.height * metresPerPixel],
  };
}

/** Fills a cover's polygons on the canvas, holes left out. */
function fillCover(
  ctx: CanvasRenderingContext2D,
  cover: CoverPolygon,
  anchor: GeoAnchor,
  grid: LocalGrid,
  metresPerPixel: number
): void {
  ctx.beginPath();
  for (const rings of polygonRings(cover.geometry)) {
    for (const ring of rings) {
      ring.forEach(([lng, lat], i) => {
        const [x, z] = toLocal(anchor, lng, lat);
        const px = (x - grid.x0) / metresPerPixel;
        const py = (z - grid.z0) / metresPerPixel;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.closePath();
    }
  }
  // Holes (a clearing in a stand) stay unpainted.
  ctx.fill("evenodd");
}
