import { describe, expect, it } from "vitest";

import {
  calloutLeaderEnd,
  COUNTY_SHAPES,
  findShape,
  isInsideCounty,
  moveInland,
  labelPosition,
  MAP_HEIGHT,
  MAP_WIDTH,
  projectPoint,
  spreadPoints,
  zoomToBounds,
  type Bounds,
} from "./mapGeometry";

describe("county shapes", () => {
  it("covers the 41 counties and the capital, inside the map frame", () => {
    expect(COUNTY_SHAPES).toHaveLength(42);
    for (const shape of COUNTY_SHAPES) {
      expect(shape.path.length).toBeGreaterThan(0);
      expect(shape.centroid[0]).toBeGreaterThan(0);
      expect(shape.centroid[0]).toBeLessThan(MAP_WIDTH);
      expect(shape.centroid[1]).toBeGreaterThan(0);
      expect(shape.centroid[1]).toBeLessThan(MAP_HEIGHT);
    }
  });

  it("finds a county by slug", () => {
    expect(findShape("cluj")?.slug).toBe("cluj");
    expect(findShape("atlantida")).toBeNull();
    expect(findShape(null)).toBeNull();
  });

  it("names every county in Romanian, with diacritics", () => {
    expect(findShape("timis")?.name).toBe("Timiș");
    expect(findShape("constanta")?.name).toBe("Constanța");
    expect(findShape("bistrita-nasaud")?.name).toBe("Bistrița-Năsăud");
    expect(COUNTY_SHAPES.every((shape) => !/[şţ]/.test(shape.name))).toBe(true);
  });

  it("projects a store inside its county bounds", () => {
    const cluj = findShape("cluj")!;
    const [x, y] = projectPoint(23.59, 46.77)!;
    expect(x).toBeGreaterThan(cluj.bounds[0][0]);
    expect(x).toBeLessThan(cluj.bounds[1][0]);
    expect(y).toBeGreaterThan(cluj.bounds[0][1]);
    expect(y).toBeLessThan(cluj.bounds[1][1]);
    expect(projectPoint(null, 46)).toBeNull();
  });
});

describe("zoomToBounds", () => {
  it("centers the bounds in the map", () => {
    const bounds: Bounds = [[100, 100], [300, 200]];
    const zoom = zoomToBounds(bounds);
    expect(zoom.x + zoom.k * 200).toBeCloseTo(MAP_WIDTH / 2);
    expect(zoom.y + zoom.k * 150).toBeCloseTo(MAP_HEIGHT / 2);
  });

  it("never zooms past the maximum scale on a tiny county", () => {
    const tiny: Bounds = [[400, 300], [402, 301]];
    expect(zoomToBounds(tiny, 0.6, 9).k).toBe(9);
  });
});

describe("spreadPoints", () => {
  it("leaves distant points where they are", () => {
    const placed = spreadPoints([{ item: "a", point: [10, 10] }, { item: "b", point: [200, 200] }], 1);
    expect(placed.map((p) => p.point)).toEqual([[10, 10], [200, 200]]);
  });

  it("separates points that would overlap on screen", () => {
    const placed = spreadPoints([{ item: "a", point: [100, 100] }, { item: "b", point: [101, 100] }], 1);
    const distance = Math.hypot(placed[0].point[0] - placed[1].point[0], placed[0].point[1] - placed[1].point[1]);
    expect(distance).toBeGreaterThan(13);
    expect(new Set(placed.map((p) => p.labelSide))).toEqual(new Set(["left", "right"]));
  });

  it("stops separating once the zoom pulls the points apart", () => {
    const placed = spreadPoints([{ item: "a", point: [100, 100] }, { item: "b", point: [103, 100] }], 9);
    expect(placed.map((p) => p.point)).toEqual([[100, 100], [103, 100]]);
  });

  it("turns the circle until every point fits", () => {
    const leftHalf = (_: string, [x]: [number, number]) => x <= 100.5;
    const placed = spreadPoints([{ item: "a", point: [100, 100] }, { item: "b", point: [100, 101] }], 1, leftHalf);
    expect(placed.every((p) => leftHalf(p.item, p.point))).toBe(true);
  });
});

describe("moveInland", () => {
  it("pulls a store on the Constanța shore onto land", () => {
    const shore = projectPoint(28.6383, 44.1733)!;
    expect(isInsideCounty("constanta", shore, 1)).toBe(false);
    const moved = moveInland("constanta", shore, 1);
    expect(isInsideCounty("constanta", moved, 1)).toBe(true);
    expect(Math.hypot(moved[0] - shore[0], moved[1] - shore[1])).toBeLessThan(15);
  });

  it("leaves an inland store where it is", () => {
    const cluj = projectPoint(23.6236, 46.7712)!;
    expect(moveInland("cluj", cluj, 1)).toEqual(cluj);
  });
});

describe("isInsideCounty", () => {
  it("tells land from the Black Sea", () => {
    expect(isInsideCounty("constanta", findShape("constanta")!.centroid, 1)).toBe(true);
    expect(isInsideCounty("constanta", projectPoint(28.75, 44.17)!, 1)).toBe(false);
  });

  it("never constrains a point in an unknown county", () => {
    expect(isInsideCounty("atlantida", [0, 0], 1)).toBe(true);
  });
});

describe("labelPosition", () => {
  it("uses the centroid when no store is in the way", () => {
    expect(labelPosition("cluj", [50, 50], [[200, 200]])).toEqual([50, 50]);
  });

  it("lifts the label above a store it would cover", () => {
    expect(labelPosition("cluj", [50, 50], [[55, 52]])).toEqual([50, 39]);
  });
});

describe("calloutLeaderEnd", () => {
  it("draws a line from București toward its label written beside it", () => {
    const end = calloutLeaderEnd("bucuresti", [100, 100]);
    const [labelX, labelY] = labelPosition("bucuresti", [100, 100], []);
    expect(end).not.toBeNull();
    expect(end![0]).toBeGreaterThan(100);
    expect(end![0]).toBeLessThan(labelX);
    expect(end![1]).toBeLessThan(labelY);
  });

  it("draws no line for a county whose label sits on it", () => {
    expect(calloutLeaderEnd("cluj", [100, 100])).toBeNull();
  });
});
