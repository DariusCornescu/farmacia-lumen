import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { useMap, useSummary } from "../../api/hooks";
import { UnknownScope } from "../../components/PageShell";
import { SegmentedControl } from "../../components/SegmentedControl";
import { StatusMessage } from "../../components/StatusMessage";
import { MEASURES } from "../../lib/measure";
import { useDocumentTitle } from "../../lib/useDocumentTitle";
import { COUNTRY, pagePath, type Scope } from "../../lib/routes";
import { useAppMeta } from "../../state/MetaContext";
import { useMeasure } from "../../state/useMeasure";
import { usePeriod } from "../../state/usePeriod";
import { useScope } from "../../state/useScope";
import { DetailPanel } from "./DetailPanel";
import { MapLegend } from "./MapLegend";
import styles from "./MapPage.module.css";
import { RomaniaMap } from "./RomaniaMap";

const MEASURE_OPTIONS = MEASURES.map(({ value, label }) => ({ value, label }));

function mapHint(level: Scope["level"]): string {
  if (level === "store") return "Esc sau un click în afara județului te întoarce la județ.";
  if (level === "county") return "Alege o farmacie, sau întoarce-te cu Esc ori cu un click în afara județului.";
  return "Alege un județ colorat ca să-i vezi farmaciile.";
}

/** Map page: the choropleth on the left, the detail panel for the current level on the right. */
export function MapPage() {
  const meta = useAppMeta();
  const resolved = useScope(meta);
  const { period } = usePeriod(meta);
  const { measure, setMeasure } = useMeasure();
  const location = useLocation();
  const navigate = useNavigate();
  const [highlightedCounty, setHighlightedCounty] = useState<string | null>(null);

  useDocumentTitle("Hartă", resolved.store?.name ?? resolved.county?.name);

  const map = useMap(period.length, measure);
  const summary = useSummary(resolved.scope, period.length, measure);

  const goTo = useCallback(
    (scope: Scope) => navigate({ pathname: pagePath("harta", scope), search: location.search }),
    [navigate, location.search],
  );
  const level = resolved.scope.level;
  const zoomed = level !== "country";
  const parentCounty = resolved.county?.slug ?? null;

  // One level up: store → its county → the whole country. The button on the map jumps straight to the country.
  const goUp = useCallback(() => {
    if (level === "store" && parentCounty) goTo({ level: "county", county: parentCounty });
    else goTo(COUNTRY);
  }, [level, parentCounty, goTo]);

  useEffect(() => {
    if (!zoomed) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") goUp();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [zoomed, goUp]);

  if (!resolved.found) return <UnknownScope page="harta" />;
  if (map.isError || summary.isError) {
    return (
      <StatusMessage
        kind="error"
        title="Harta nu a putut fi încărcată"
        action={
          <button type="button" onClick={() => { map.refetch(); summary.refetch(); }}>
            Încearcă din nou
          </button>
        }
      >
        Verifică dacă serverul API rulează.
      </StatusMessage>
    );
  }
  if (!map.data || !summary.data) return <StatusMessage title="Se încarcă harta…" />;

  return (
    <div className={styles.layout}>
      <section className={styles.mapCard} aria-label="Hartă">
        <div className={styles.toolbar}>
          <div className={styles.measure}>
            <span className={styles.measureLabel} id="masura-harta">
              Colorează harta după
            </span>
            <SegmentedControl label="Colorează harta după" options={MEASURE_OPTIONS} value={measure} onChange={setMeasure} />
          </div>
          <p className={styles.hint}>
            {mapHint(level)}
          </p>
        </div>
        <RomaniaMap
          counties={map.data.counties}
          stores={map.data.stores}
          measure={map.data.measure}
          months={map.data.sparkline_months}
          selectedCounty={resolved.county?.slug ?? null}
          selectedStore={resolved.store?.slug ?? null}
          highlightedCounty={highlightedCounty}
          onSelectCounty={(county) => goTo({ level: "county", county })}
          onSelectStore={(store) => goTo({ level: "store", store })}
          onBack={goUp}
          onReset={() => goTo(COUNTRY)}
        />
        <MapLegend measure={map.data.measure} steps={map.data.legend} />
      </section>
      <DetailPanel
        resolved={resolved}
        summary={summary.data}
        measure={summary.data.measure}
        search={location.search}
        onHighlightCounty={setHighlightedCounty}
      />
    </div>
  );
}
