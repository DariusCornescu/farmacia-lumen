import { useMemo, useRef, useState } from "react";

import { useElementWidth } from "../../lib/useElementWidth";

import type { MapCounty, MapStore, Measure } from "../../api/types";
import { formatMeasure, formatMeasureShort, TARGET_LABEL } from "../../lib/measure";
import {
  calloutLeaderEnd,
  COUNTY_SHAPES,
  findShape,
  isInsideCounty,
  labelPosition,
  MAP_HEIGHT,
  MAP_WIDTH,
  moveInland,
  NO_ZOOM,
  projectPoint,
  spreadPoints,
  zoomToBounds,
  type CountyShape,
  type Point,
} from "./mapGeometry";
import styles from "./RomaniaMap.module.css";
import { StoreTooltip } from "./StoreTooltip";

interface Props {
  counties: MapCounty[];
  stores: MapStore[];
  measure: Measure;
  months: string[];
  selectedCounty: string | null;
  selectedStore: string | null;
  highlightedCounty: string | null;
  onSelectCounty: (slug: string) => void;
  onSelectStore: (slug: string) => void;
  /** Goes up one level, for a click outside the selected county. */
  onBack: () => void;
  /** Goes straight back to the whole country. */
  onReset: () => void;
}

interface Hover {
  store: MapStore;
  left: number;
  top: number;
}

interface CountyHover {
  name: string;
  /** Null for a county without pharmacies. */
  county: MapCounty | null;
  left: number;
  top: number;
}

const POINT_RADIUS = 5;
const TOOLTIP_WIDTH = 240;
const TOOLTIP_HEIGHT = 200;
const COUNTY_TIP_WIDTH = 200;
const COUNTY_TIP_HEIGHT = 76;
const LABEL_SCREEN_PX = 8; // smallest size, in screen pixels, at which a value on the map stays readable
const DOT_SCREEN_PX = 3.2;
const COUNTRY_DOT_SCALE = 0.7; // at country level the counties tell the story, so store points step back

function countyFill(measure: Measure, county: MapCounty | undefined): string {
  if (!county) return "var(--map-empty)";
  if (measure === "target") {
    const status = county.target_status;
    return status && status !== "no_data" ? `var(--map-target-${status})` : "var(--map-empty)";
  }
  return county.bucket ? `var(--map-${measure}-${county.bucket})` : "var(--map-empty)";
}

/** Runs the action on Enter or Space, the keys that activate a link or button. */
function onActivate(action: () => void) {
  return (event: React.KeyboardEvent) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    action();
  };
}

function CountyTipDetails({ county, measure }: { county: MapCounty; measure: Measure }) {
  const status = measure === "target" && county.target_status ? ` · ${TARGET_LABEL[county.target_status]}` : "";
  const stores = county.store_count === 1 ? "1 farmacie" : `${county.store_count} farmacii`;
  return (
    <>
      <span>
        {formatMeasure(measure, county.value)}
        {status}
      </span>
      <span className={styles.countyTipHint}>{stores} · click pentru detalii</span>
    </>
  );
}

/** Choropleth of Romania by county with the stores as points. Zooms on the selected county. */
export function RomaniaMap(props: Props) {
  const { counties, stores, measure, months, selectedCounty, selectedStore, highlightedCounty } = props;
  const wrapperRef = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<Hover | null>(null);
  const [countyHover, setCountyHover] = useState<CountyHover | null>(null);
  // Map units per screen pixel: above 1 when the map is drawn smaller than its natural size (phones).
  const width = useElementWidth(wrapperRef);
  const unit = width > 0 ? MAP_WIDTH / width : 1;
  const labelSize = Math.max(11, LABEL_SCREEN_PX * unit);
  const dotRadius = Math.max(POINT_RADIUS, DOT_SCREEN_PX * unit);

  const countyBySlug = useMemo(() => new Map(counties.map((c) => [c.slug, c])), [counties]);
  const selectedShape = findShape(selectedCounty);
  const zoom = selectedShape ? zoomToBounds(selectedShape.bounds) : NO_ZOOM;
  const points = useMemo(() => {
    const projected = stores.flatMap((store) => {
      const point = projectPoint(store.lon, store.lat);
      return point ? [{ item: store, point: moveInland(store.county_slug, point, zoom.k) }] : [];
    });
    const onLand = (store: MapStore, point: Point) => isInsideCounty(store.county_slug, point, zoom.k);
    // Spread points stay on land too: the circle turns first, and a point still in the sea is pulled inland.
    return spreadPoints(projected, zoom.k, onLand).map((placed) => ({
      ...placed,
      point: moveInland(placed.item.county_slug, placed.point, zoom.k),
    }));
  }, [stores, zoom.k]);
  const zoomed = selectedShape !== null;
  const outlined = findShape(selectedCounty ?? highlightedCounty);

  const showTooltip = (store: MapStore, element: Element) => {
    const wrapper = wrapperRef.current;
    if (!wrapper) return;
    const box = wrapper.getBoundingClientRect();
    const dot = element.getBoundingClientRect();
    const centerX = dot.left + dot.width / 2 - box.left;
    const centerY = dot.top + dot.height / 2 - box.top;
    const left = Math.min(Math.max(centerX - TOOLTIP_WIDTH / 2, 8), box.width - TOOLTIP_WIDTH - 8);
    const below = centerY + 16;
    const top = below + TOOLTIP_HEIGHT > box.height ? Math.max(centerY - TOOLTIP_HEIGHT - 16, 8) : below;
    setHover({ store, left, top });
  };

  const showCountyTip = (shape: CountyShape, clientX: number, clientY: number) => {
    const wrapper = wrapperRef.current;
    if (!wrapper) return;
    const box = wrapper.getBoundingClientRect();
    const left = Math.min(Math.max(clientX - box.left + 14, 8), box.width - COUNTY_TIP_WIDTH - 8);
    const below = clientY - box.top + 16;
    const top = below + COUNTY_TIP_HEIGHT > box.height ? Math.max(clientY - box.top - COUNTY_TIP_HEIGHT - 12, 8) : below;
    const county = countyBySlug.get(shape.slug) ?? null;
    setCountyHover({ name: county?.name ?? shape.name, county, left, top });
  };

  const showCountyTipAtCenter = (shape: CountyShape, element: Element) => {
    const box = element.getBoundingClientRect();
    showCountyTip(shape, box.left + box.width / 2, box.top + box.height / 2);
  };

  const handleCountyClick = (slug: string) => {
    setCountyHover(null);
    if (zoomed) {
      // While zoomed, a click anywhere outside the selected county goes up one level.
      if (slug !== selectedCounty) props.onBack();
      return;
    }
    if (countyBySlug.has(slug)) props.onSelectCounty(slug);
  };

  return (
    <div className={styles.wrapper} ref={wrapperRef}>
      <svg
        className={styles.map}
        viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
        role="group"
        aria-label="Harta României pe județe"
      >
        <rect className={styles.backdrop} width={MAP_WIDTH} height={MAP_HEIGHT} onClick={zoomed ? props.onBack : undefined} />
        <g
          className={styles.zoomLayer}
          data-zoomed={zoomed}
          style={{ transform: `translate(${zoom.x}px, ${zoom.y}px) scale(${zoom.k})` }}
        >
          {COUNTY_SHAPES.map((shape) => {
            const county = countyBySlug.get(shape.slug);
            const clickable = county !== undefined && !zoomed;
            return (
              <path
                key={shape.slug}
                d={shape.path}
                className={styles.county}
                style={{ fill: countyFill(measure, county) }}
                data-dimmed={zoomed && shape.slug !== selectedCounty}
                data-clickable={clickable}
                role={clickable ? "link" : undefined}
                tabIndex={clickable ? 0 : undefined}
                aria-label={county ? `${county.name}: ${formatMeasure(measure, county.value)}` : undefined}
                onClick={() => handleCountyClick(shape.slug)}
                onKeyDown={clickable ? onActivate(() => props.onSelectCounty(shape.slug)) : undefined}
                onMouseMove={zoomed ? undefined : (event) => showCountyTip(shape, event.clientX, event.clientY)}
                onMouseLeave={zoomed ? undefined : () => setCountyHover(null)}
                onFocus={clickable ? (event) => showCountyTipAtCenter(shape, event.currentTarget) : undefined}
                onBlur={clickable ? () => setCountyHover(null) : undefined}
              />
            );
          })}

          {outlined && <path d={outlined.path} className={styles.outline} />}

          {!zoomed &&
            COUNTY_SHAPES.map((shape) => {
              const county = countyBySlug.get(shape.slug);
              if (!county || county.value === null) return null;
              const inCounty: Point[] = points.filter((p) => p.item.county_slug === shape.slug).map((p) => p.point);
              const [x, y] = labelPosition(shape.slug, shape.centroid, inCounty);
              const label = (
                <text x={x} y={y} className={styles.valueLabel} style={{ fontSize: labelSize }}>
                  {formatMeasureShort(measure, county.value)}
                </text>
              );
              const leaderEnd = calloutLeaderEnd(shape.slug, shape.centroid);
              if (!leaderEnd) return <g key={shape.slug}>{label}</g>;
              // The county is too small to hit, so its label beside it opens it too.
              // Keyboard users reach the county through its shape, so the callout stays out of the tab order.
              return (
                <g
                  key={shape.slug}
                  className={styles.callout}
                  aria-hidden="true"
                  onClick={() => handleCountyClick(shape.slug)}
                  onMouseMove={(event) => showCountyTip(shape, event.clientX, event.clientY)}
                  onMouseLeave={() => setCountyHover(null)}
                >
                  <line
                    className={styles.calloutLine}
                    x1={shape.centroid[0]}
                    y1={shape.centroid[1]}
                    x2={leaderEnd[0]}
                    y2={leaderEnd[1]}
                  />
                  {label}
                </g>
              );
            })}

          {points.map(({ item: store, point: [x, y], labelSide }) => {
            const inFocus = !zoomed || store.county_slug === selectedCounty;
            return (
              <g
                key={store.slug}
                className={styles.store}
                data-status={store.status}
                data-selected={store.slug === selectedStore}
                data-dimmed={!inFocus}
                role="link"
                tabIndex={inFocus ? 0 : -1}
                aria-label={`Farmacia ${store.name}, ${store.city}`}
                onClick={() => props.onSelectStore(store.slug)}
                onKeyDown={onActivate(() => props.onSelectStore(store.slug))}
                onMouseEnter={(event) => {
                  setCountyHover(null);
                  showTooltip(store, event.currentTarget);
                }}
                onMouseLeave={() => setHover(null)}
                onFocus={(event) => showTooltip(store, event.currentTarget)}
                onBlur={() => setHover(null)}
              >
                <circle className={styles.hit} cx={x} cy={y} r={(dotRadius * 2.2) / zoom.k} />
                <circle className={styles.dot} cx={x} cy={y} r={(zoomed ? dotRadius : dotRadius * COUNTRY_DOT_SCALE) / zoom.k} />
                {zoomed && inFocus && (
                  <text
                    className={styles.storeLabel}
                    x={x + ((labelSide === "left" ? -1 : 1) * (dotRadius + 5)) / zoom.k}
                    y={y + 4 / zoom.k}
                    textAnchor={labelSide === "left" ? "end" : "start"}
                    style={{ fontSize: `${Math.max(13, 10 * unit) / zoom.k}px` }}
                  >
                    {store.name}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>

      {zoomed && (
        <button type="button" className={styles.reset} onClick={props.onReset}>
          ← Toată țara
        </button>
      )}
      {countyHover && !hover && (
        <div className={styles.countyTip} style={{ left: countyHover.left, top: countyHover.top }} role="tooltip">
          <strong>{countyHover.name}</strong>
          {countyHover.county ? (
            <CountyTipDetails county={countyHover.county} measure={measure} />
          ) : (
            <span className={styles.countyTipHint}>Nicio farmacie aici</span>
          )}
        </div>
      )}
      {hover && <StoreTooltip store={hover.store} months={months} left={hover.left} top={hover.top} />}
    </div>
  );
}
