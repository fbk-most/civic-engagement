import { describe, expect, it, vi } from "vitest";
import type { DiscreteElement } from "../../api/types";

// traffic.ts pulls in browser-only modules (debug parameters read from the URL).
vi.stubGlobal("window", { location: { search: "" } });
const { buildRoadNetwork } = await import("./traffic");

// 1 m = 1 unit of longitude/latitude: positions read as metres.
const anchor = { lng0: 0, lat0: 0, metersPerLng: 1, metersPerLat: 1 };
const site: GeoJSON.Polygon = { type: "Polygon", coordinates: [[[-100, -100], [100, -100], [100, 100], [-100, 100], [-100, -100]]] };

const element = (id: string, type: string, coordinates: number[][], properties: Record<string, unknown>): DiscreteElement => ({
  id, type, properties, source: "baseline", intervention_id: null,
  geometry: { type: "LineString", coordinates },
});

describe("buildRoadNetwork with lane paths", () => {
  const lanes = [
    element("l1", "lane_path", [[0, 0], [40, 0]], { modes: ["car", "bus"], minor: false, path_kind: "lane" }),
    element("l2", "lane_path", [[40, 0], [50, 10]], { modes: ["car", "bus"], minor: false, path_kind: "connector" }),
    element("bus", "lane_path", [[0, 4], [40, 4]], { modes: ["bus"], minor: false, path_kind: "lane" }),
  ];

  it("drives cars one way along the lanes, not on bus-only ones", () => {
    const network = buildRoadNetwork(lanes, anchor, site);
    const cars = network.edges.filter((e) => !e.busOnly);
    expect(cars).toHaveLength(2);
    expect(network.edges.every((e) => e.offset === 0)).toBe(true);
    expect(network.entries.every((i) => !network.edges[i].busOnly)).toBe(true);
    const [a, b] = cars;
    expect(network.nodes[a.from]).toEqual([0, -0]);
    expect(a.to).toBe(b.from);
    expect(b.limit).toBeLessThan(a.limit);   // a turn is taken slower
  });

  it("joins a street's loose ends to the nearest lane start and end", () => {
    const street = element("s", "street", [[-30, 0], [-8, 0]], { oneway: "yes", width: 7, highway: "primary" });
    const beyond = element("t", "street", [[58, 18], [90, 50]], { oneway: "yes", width: 7, highway: "primary" });
    const network = buildRoadNetwork([...lanes, street, beyond], anchor, site);
    const at = (x: number, y: number) => network.nodes.findIndex((p) => p[0] === x && p[1] === -y);
    const has = (from: number, to: number) => network.edges.some((e) => e.from === from && e.to === to);
    expect(has(at(-8, 0), at(0, 0))).toBe(true);     // street end -> lane start
    expect(has(at(50, 10), at(58, 18))).toBe(true);  // lane end -> street start
    expect(has(at(58, 18), at(50, 10))).toBe(false); // not against the street's one way
  });

  it("keeps cars off streets cut off from the lanes", () => {
    const loop = element("loop", "street", [[0, 60], [30, 60], [30, 80]], { width: 5, highway: "service" });
    const network = buildRoadNetwork([...lanes, loop], anchor, site);
    expect(network.edges).toHaveLength(2);
  });

  it("lets buses in on the bus lanes, and only where there are some", () => {
    const joined = [...lanes, element("bus2", "lane_path", [[40, 4], [50, 10]], { modes: ["bus"], minor: false, path_kind: "connector" })];
    const network = buildRoadNetwork(joined, anchor, site);
    expect(network.busEntries.some((i) => network.edges[i].busOnly)).toBe(true);
    expect(buildRoadNetwork(lanes.slice(0, 2), anchor, site).busEntries).toHaveLength(0);
  });
});
