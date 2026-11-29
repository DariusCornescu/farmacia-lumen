/** Geometry of the Romania map: projected county shapes, store positions and the zoom transform. */
import { geoContains, geoMercator, geoPath } from "d3-geo";
import type { FeatureCollection, Polygon } from "geojson";

import countiesJson from "../../assets/romania-counties.json";

export const MAP_WIDTH = 800;
export const MAP_HEIGHT = 580;
const MAP_PADDING = 14;

export type Point = [number, number];
export type Bounds = [Point, Point];

export interface CountyShape {
  slug: string;
  /** Romanian name with diacritics, for counties the API knows nothing about. */
  name: string;
  path: string;
  centroid: Point;
  bounds: Bounds;
}

export interface ZoomTransform {
  x: number;
  y: number;
  k: number;
}

export const NO_ZOOM: ZoomTransform = { x: 0, y: 0, k: 1 };

const collection = countiesJson as unknown as FeatureCollection<Polygon, { slug: string; name: string }>;

const projection = geoMercator().fitExtent(
  [
    [MAP_PADDING, MAP_PADDING],
    [MAP_WIDTH - MAP_PADDING, MAP_HEIGHT - MAP_PADDING],
  ],
  collection,
);
const pathGenerator = geoPath(projection);

export const COUNTY_SHAPES: CountyShape[] = collection.features.map((feature) => ({
  slug: feature.properties.slug,
  name: feature.properties.name,
  path: pathGenerator(feature) ?? "",
  centroid: pathGenerator.centroid(feature),
  bounds: pathGenerator.bounds(feature),
}));

export function findShape(slug: string | null): CountyShape | null {
  return COUNTY_SHAPES.find((shape) => shape.slug === slug) ?? null;
}

const LAND_MARGIN = 6; // screen pixels a point keeps from the county edge, so the dot never sits in the sea

/**
 * Whether a map position lies inside the county, at least `LAND_MARGIN` screen pixels from its edge.
 * Unknown counties never constrain a point.
 */
export function isInsideCounty(slug: string, [x, y]: Point, zoom: number): boolean {
  const feature = collection.features.find((f) => f.properties.slug === slug);
  if (!feature) return true;
  const margin = LAND_MARGIN / zoom;
  const probes: Point[] = [[x, y], [x + margin, y], [x - margin, y], [x, y + margin], [x, y - margin]];
  return probes.every((probe) => {
    const lonLat = projection.invert?.(probe);
    return lonLat ? geoContains(feature, lonLat) : true;
  });
}

const INLAND_STEPS = 50;

/**
 * Moves a point that sits on the coast (a store in Constanța) toward the county's center,
 * just far enough that its dot is drawn on land at this zoom.
 */
export function moveInland(slug: string, point: Point, zoom: number): Point {
  const shape = findShape(slug);
  if (!shape || isInsideCounty(slug, point, zoom)) return point;
  const [cx, cy] = shape.centroid;
  for (let step = 1; step <= INLAND_STEPS; step++) {
    const t = step / INLAND_STEPS;
    const candidate: Point = [point[0] + (cx - point[0]) * t, point[1] + (cy - point[1]) * t];
    if (isInsideCounty(slug, candidate, zoom)) return candidate;
  }
  return shape.centroid;
}

/** Map position of a longitude/latitude pair. */
export function projectPoint(lon: number | null, lat: number | null): Point | null {
  if (lon === null || lat === null) return null;
  return projection([lon, lat]);
}

/**
 * Transform that centers the bounds and makes them fill `fill` of the map,
 * never zooming past `maxScale` so a tiny county such as București stays readable.
 */
export function zoomToBounds(bounds: Bounds, fill = 0.6, maxScale = 9): ZoomTransform {
  const [[x0, y0], [x1, y1]] = bounds;
  const widthRatio = (x1 - x0) / MAP_WIDTH;
  const heightRatio = (y1 - y0) / MAP_HEIGHT;
  const k = Math.min(maxScale, fill / Math.max(widthRatio, heightRatio));
  return {
    k,
    x: MAP_WIDTH / 2 - (k * (x0 + x1)) / 2,
    y: MAP_HEIGHT / 2 - (k * (y0 + y1)) / 2,
  };
}

export interface PlacedPoint<T> {
  item: T;
  point: Point;
  /** Side on which a name label fits without covering a neighbor. */
  labelSide: "left" | "right";
}

const OVERLAP_DISTANCE = 13; // screen pixels under which two points cover each other
const SPREAD_RADIUS = 9; // screen pixels from the shared center to each spread point

const SPREAD_TURNS = 12; // rotations of the circle tried until every point lands where it fits

/**
 * Moves points that would overlap on screen (stores in the same city) onto a small circle
 * around their shared center, so each one stays visible and clickable at the current zoom.
 * The circle is turned until `fits` accepts every point (a coastal city keeps its points on land).
 */
export function spreadPoints<T>(
  points: { item: T; point: Point }[],
  zoom: number,
  fits: (item: T, point: Point) => boolean = () => true,
): PlacedPoint<T>[] {
  const clusters: { item: T; point: Point }[][] = [];
  for (const entry of points) {
    const near = clusters.find((cluster) =>
      cluster.some(
        (other) =>
          Math.hypot(other.point[0] - entry.point[0], other.point[1] - entry.point[1]) * zoom < OVERLAP_DISTANCE,
      ),
    );
    if (near) near.push(entry);
    else clusters.push([entry]);
  }

  return clusters.flatMap((cluster) => {
    if (cluster.length === 1) return [{ ...cluster[0], labelSide: "right" as const }];
    const centerX = cluster.reduce((total, entry) => total + entry.point[0], 0) / cluster.length;
    const centerY = cluster.reduce((total, entry) => total + entry.point[1], 0) / cluster.length;
    const placeAt = (turn: number) =>
      cluster.map((entry, index) => {
        // Start on the left and go around, so two points sit side by side.
        const angle = Math.PI + (2 * Math.PI * (index + turn / SPREAD_TURNS)) / cluster.length;
        const dx = (Math.cos(angle) * SPREAD_RADIUS) / zoom;
        const dy = (Math.sin(angle) * SPREAD_RADIUS) / zoom;
        const point: Point = [centerX + dx, centerY + dy];
        return { item: entry.item, point, labelSide: dx < 0 ? ("left" as const) : ("right" as const) };
      });
    for (let turn = 0; turn < SPREAD_TURNS; turn++) {
      const placed = placeAt(turn);
      if (placed.every((p) => fits(p.item, p.point))) return placed;
    }
    return placeAt(0);
  });
}

const LABEL_CLEARANCE_X = 30;
const LABEL_CLEARANCE_Y = 12;
const LABEL_LIFT = 13;

// București sits inside Ilfov and both are tiny, so their values are written beside them.
const LABEL_OFFSETS: Record<string, Point> = {
  bucuresti: [40, 18],
  ilfov: [-36, -16],
};

const LEADER_LENGTH = 0.55; // share of the label offset covered by the line from the county to its label

/**
 * For a county whose value is written beside it, the end of the line drawn from the county
 * to the label; null when the value sits on the county itself.
 */
export function calloutLeaderEnd(slug: string, centroid: Point): Point | null {
  const offset = LABEL_OFFSETS[slug];
  if (!offset) return null;
  return [centroid[0] + offset[0] * LEADER_LENGTH, centroid[1] + offset[1] * LEADER_LENGTH];
}

/** Where to write a county value: at its centroid, lifted above any store point it would cover. */
export function labelPosition(slug: string, centroid: Point, storePoints: Point[]): Point {
  const offset = LABEL_OFFSETS[slug];
  if (offset) return [centroid[0] + offset[0], centroid[1] + offset[1]];
  const covered = storePoints.filter(
    ([x, y]) => Math.abs(x - centroid[0]) < LABEL_CLEARANCE_X && Math.abs(y - centroid[1]) < LABEL_CLEARANCE_Y,
  );
  if (covered.length === 0) return centroid;
  const highest = Math.min(...covered.map(([, y]) => y));
  return [centroid[0], highest - LABEL_LIFT];
}
