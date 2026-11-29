import { useState } from "react";
import { Link } from "react-router-dom";

import type { CountyRank, Measure, StoreProfile, StoreRow, SummaryResponse } from "../../api/types";
import { Breadcrumb } from "../../components/Breadcrumb";
import { KpiRow } from "../../components/KpiRow";
import { Sparkline } from "../../components/Sparkline";
import { formatDate, formatInt, formatLei, formatPct } from "../../lib/format";
import { formatMeasure, measureLabel, TARGET_LABEL } from "../../lib/measure";
import { pagePath, periodSearch } from "../../lib/routes";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./DetailPanel.module.css";

const TOP_COUNT = 5;

interface Props {
  resolved: ResolvedScope;
  summary: SummaryResponse;
  measure: Measure;
  /** Query string kept on every link so the period and measure survive navigation. */
  search: string;
  onHighlightCounty: (slug: string | null) => void;
}

function panelTitle({ county, store }: ResolvedScope): string {
  if (store) return `Farmacia ${store.name}`;
  if (county) return county.name;
  return "Toată țara";
}

/** Color family of a bar: green for revenue, blue for profit, the target state for target. */
function barTone(measure: Measure, row: CountyRank): string {
  return measure === "target" ? row.target_status : measure;
}

interface CountryProps {
  counties: CountyRank[];
  measure: Measure;
  search: string;
  onHighlight: (slug: string | null) => void;
}

function CountryBlock({ counties, measure, search, onHighlight }: CountryProps) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll ? counties : counties.slice(0, TOP_COUNT);
  return (
    <section className={styles.block}>
      <h2 className={styles.blockTitle}>
        {showAll ? "Toate județele" : `Primele ${TOP_COUNT} județe`} după {measureLabel(measure).toLowerCase()}
      </h2>
      <ol className={styles.rank}>
        {visible.map((county) => (
          <li key={county.slug}>
            <Link
              to={{ pathname: pagePath("harta", { level: "county", county: county.slug }), search }}
              className={styles.rankRow}
              onMouseEnter={() => onHighlight(county.slug)}
              onMouseLeave={() => onHighlight(null)}
              onFocus={() => onHighlight(county.slug)}
              onBlur={() => onHighlight(null)}
            >
              <span className={styles.rankName}>{county.name}</span>
              <span className={styles.rankValue}>
                {formatMeasure(measure, county.value)}
                <span className={styles.chevron} aria-hidden="true">
                  ›
                </span>
              </span>
              <span className={styles.barTrack} aria-hidden="true">
                <span className={styles.bar} data-tone={barTone(measure, county)} style={{ width: `${county.bar_pct}%` }} />
              </span>
            </Link>
          </li>
        ))}
      </ol>
      <button type="button" className={styles.more} onClick={() => setShowAll(!showAll)} aria-expanded={showAll}>
        {showAll ? "Arată doar primele 5" : `Arată toate (${counties.length})`}
      </button>
    </section>
  );
}

const STATUS_CHIP = { closed: "închisă", new: "deschisă recent", open: null } as const;

function CountyBlock({ members, stores, search }: { members: number | null; stores: StoreRow[]; search: string }) {
  return (
    <>
      <p className={styles.stat}>
        <span>Clienți cu card</span>
        <strong>{formatInt(members)}</strong>
      </p>
      <section className={styles.block}>
        <h2 className={styles.blockTitle}>{stores.length === 1 ? "Farmacia din județ" : `Cele ${stores.length} farmacii`}</h2>
        <ul className={styles.stores}>
          {stores.map((store) => (
            <li key={store.slug}>
              <Link to={{ pathname: pagePath("harta", { level: "store", store: store.slug }), search }} className={styles.storeRow}>
                <span className={styles.storeName}>
                  {store.name}
                  {STATUS_CHIP[store.status] && <span className={styles.chip}>{STATUS_CHIP[store.status]}</span>}
                </span>
                <Sparkline values={store.sparkline} label={`Venitul pe 18 luni pentru ${store.name}`} width={84} height={26} />
                <span className={styles.storeFigures}>
                  <span>{formatLei(store.revenue)}</span>
                  <span className={styles.target} data-tone={store.target_status}>
                    {store.target_pct === null ? TARGET_LABEL.no_data : `${formatPct(store.target_pct)} din target`}
                    <span className={styles.chevron} aria-hidden="true">
                      ›
                    </span>
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

function storeLabelText(label: StoreProfile["label"]): string {
  if (label.kind === "closed") return `Închisă pe ${formatDate(label.date)}`;
  if (label.kind === "opened_recently") return `Deschisă recent, pe ${formatDate(label.date)}`;
  return `Deschisă din ${label.date.slice(0, 4)}`;
}

function StoreBlock({ store }: { store: StoreProfile }) {
  return (
    <section className={styles.block}>
      <p className={styles.address}>
        {store.address ? `${store.address}, ` : ""}
        {store.city}
      </p>
      <p>
        <span className={styles.chip} data-kind={store.label.kind}>
          {storeLabelText(store.label)}
        </span>
      </p>
      <dl className={styles.facts}>
        <div>
          <dt>Suprafață</dt>
          <dd>{store.sqm === null ? "—" : `${formatInt(store.sqm)} m²`}</dd>
        </div>
        <div>
          <dt>Angajați</dt>
          <dd>{formatInt(store.staff)}</dd>
        </div>
        <div>
          <dt>Bonuri cu card</dt>
          <dd>{formatPct(store.card_receipt_share_pct)}</dd>
        </div>
      </dl>
    </section>
  );
}

/** Right-hand panel of the map page. Its content follows the level: country, county or store. */
export function DetailPanel({ resolved, summary, measure, search, onHighlightCounty }: Props) {
  return (
    <aside className={styles.panel} aria-label="Detalii">
      <Breadcrumb page="harta" resolved={resolved} search={search} />
      <h1 className={styles.title}>{panelTitle(resolved)}</h1>
      {summary.store && <StoreBlock store={summary.store} />}
      <KpiRow kpis={summary.kpis} compact />
      {summary.counties && (
        <CountryBlock counties={summary.counties} measure={measure} search={search} onHighlight={onHighlightCounty} />
      )}
      {summary.stores && <CountyBlock members={summary.card_members} stores={summary.stores} search={search} />}
      <Link to={{ pathname: pagePath("grafice", resolved.scope), search: periodSearch(search) }} className={styles.crossLink}>
        Vezi graficele pentru {resolved.store?.name ?? resolved.county?.name ?? "toată țara"} →
      </Link>
    </aside>
  );
}
