/** Snow, above a snow line the pack sets for the date shown
 * (`FrontendPack.scene3d.season`): on the painted terrain, and on what
 * stands on it (the forest's crowns), as a shader patch on their materials.
 * Nothing is rebuilt when the date changes: the line is a uniform, shared
 * by every patched material of a `MaterialLibrary`.
 *
 * The line isn't drawn as a contour: it wanders by a noise over the ground
 * (SNOW_FADE_M up or down), so the snow's edge is ragged; on the terrain,
 * faces turned south hold it SOUTH_RAISE_M higher (they melt first), and
 * slopes too steep to hold it stay bare.
 */

import * as THREE from "three";
import type { Terrain } from "./terrain";

/** What the pack says of the ground on a date (FrontendPack.scene3d.season). */
export interface GroundSeason {
  /** Metres above sea level above which snow lies; null for none. */
  snowLineM: number | null;
  /** Colours over the painted covers of the pack's seasonal types
   * (`FrontendPack.scene3d.seasonalCovers`), by cover type: [the colour, as
   * a cover surface's (sRGB, before its texture), how much of it, 0-1]. A
   * type left out keeps its painted colour. */
  coverTints?: Record<string, [color: number, amount: number]>;
}

export interface SnowUniforms {
  /** The line, in the local frame's y; far above everything for none. */
  snowLine: { value: number };
  snowFade: { value: number };
  snowColor: { value: THREE.Color };
}

const NO_SNOW = 1e7;
const SNOW_FADE_M = 60;
const SOUTH_RAISE_M = 120;

export function snowUniforms(): SnowUniforms {
  return {
    snowLine: { value: NO_SNOW },
    snowFade: { value: SNOW_FADE_M },
    snowColor: { value: new THREE.Color(0xf2f5f8) },
  };
}

/** Sets the line (m a.s.l., or null for none) on the terrain's frame. */
export function setSnowLine(uniforms: SnowUniforms, lineM: number | null, terrain: Terrain): void {
  uniforms.snowLine.value = lineM === null || terrain.flat ? NO_SNOW : lineM - terrain.baseElevationM;
}

/** Patches `material` to show snow above the line: `cover` is how white it
 * turns at most (a crown shows its needles through); `ground` adds the
 * terrain's rules (south faces, steep slopes). Once per material. */
export function addSnow(
  material: THREE.Material,
  uniforms: SnowUniforms,
  { cover = 1, ground = false }: { cover?: number; ground?: boolean } = {}
): void {
  if (material.userData.snow) return;
  material.userData.snow = true;
  const previous = material.onBeforeCompile.bind(material);
  const previousKey = material.customProgramCacheKey.bind(material);
  material.onBeforeCompile = (shader, renderer) => {
    previous(shader, renderer);
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vSnowWorld;\nvarying vec3 vSnowUp;")
      .replace(
        "#include <project_vertex>",
        [
          "#include <project_vertex>",
          "  vec4 snowWorld = vec4(transformed, 1.0);",
          "  vec3 snowNormal = objectNormal;",
          "  #ifdef USE_INSTANCING",
          "    snowWorld = instanceMatrix * snowWorld;",
          "    snowNormal = mat3(instanceMatrix) * snowNormal;",
          "  #endif",
          "  vSnowWorld = (modelMatrix * snowWorld).xyz;",
          "  vSnowUp = normalize(mat3(modelMatrix) * snowNormal);",
        ].join("\n")
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        [
          "#include <common>",
          "uniform float snowLine;",
          "uniform float snowFade;",
          "uniform vec3 snowColor;",
          "varying vec3 vSnowWorld;",
          "varying vec3 vSnowUp;",
          "float snowHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
          "float snowNoise(vec2 p) {",
          "  vec2 i = floor(p);",
          "  vec2 f = fract(p);",
          "  vec2 u = f * f * (3.0 - 2.0 * f);",
          "  return mix(mix(snowHash(i), snowHash(i + vec2(1.0, 0.0)), u.x),",
          "             mix(snowHash(i + vec2(0.0, 1.0)), snowHash(i + vec2(1.0, 1.0)), u.x), u.y);",
          "}",
        ].join("\n")
      )
      .replace(
        "#include <color_fragment>",
        [
          "#include <color_fragment>",
          "  float wander = snowNoise(vSnowWorld.xz / 90.0) * 0.65 + snowNoise(vSnowWorld.xz / 17.0) * 0.35;",
          "  float line = snowLine + (wander - 0.5) * 2.0 * snowFade;",
          ground ? `  line += max(vSnowUp.z, 0.0) * ${SOUTH_RAISE_M.toFixed(1)};` : "",
          "  float snow = smoothstep(line - 0.25 * snowFade, line + 0.25 * snowFade, vSnowWorld.y);",
          ground ? "  snow *= smoothstep(0.55, 0.75, abs(vSnowUp.y));" : "",
          `  diffuseColor.rgb = mix(diffuseColor.rgb, snowColor, snow * ${cover.toFixed(3)});`,
        ].join("\n")
      );
  };
  material.customProgramCacheKey = () => `${previousKey()}|snow:${cover}:${ground}`;
  material.needsUpdate = true;
}
