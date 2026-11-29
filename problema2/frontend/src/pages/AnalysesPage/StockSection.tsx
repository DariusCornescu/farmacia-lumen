import { Link, useLocation, useSearchParams } from "react-router-dom";

import { useAnalysis } from "../../api/hooks";
import type { NamedRef, StockProducts, StockStatus, StockStoreRow, StockStores } from "../../api/types";
import { DataCard } from "../../components/DataCard";
import { Pager } from "../../components/Pager";
import { formatFixed } from "../../lib/chartFormat";
import { formatDate, formatInt, formatMonthRange, formatPct } from "../../lib/format";
import { pagePath, periodSearch } from "../../lib/routes";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import {
  formatDays,
  PAGE_PARAM,
  parsePage,
  parseStatuses,
  shortMonthName,
  STATUS_LABEL,
  STATUS_MARK,
  STATUS_PARAM,
  STOCK_STATUSES,
  statusesParam,
  toggleStatus,
} from "./stockView";

interface Props {
  resolved: ResolvedScope;
  months: number;
  category: NamedRef | null;
}

/** Stock: days of cover and days out of stock per store, then every product, most urgent first. */
export function StockSection({ resolved, months, category }: Props) {
  return (
    <>
      <p className={styles.question}>Unde lipsește marfa sau e prea multă, și câte zile ține stocul fiecărei farmacii?</p>
      <StockStoresCard resolved={resolved} months={months} />
      <StockProductsCard resolved={resolved} months={months} category={category} />
    </>
  );
}

function StatusBadge({ status }: { status: StockStatus }) {
  return (
    <span className={styles.status} data-status={status}>
      <span aria-hidden="true">{STATUS_MARK[status]}</span> {STATUS_LABEL[status]}
    </span>
  );
}

function StockStoresCard({ resolved, months }: { resolved: ResolvedScope; months: number }) {
  const query = useAnalysis<StockStores>("stock/stores", resolved.scope, months);
  const search = periodSearch(useLocation().search);
  const single = resolved.scope.level === "store";
  const subtitle = query.data
    ? `Stocul la ${formatDate(query.data.as_of)}; zilele fără stoc din ${formatMonthRange(query.data.period.months)}.`
    : undefined;

  const storeCell = (row: StockStoreRow) => (
    <Link to={{ pathname: pagePath("analize/stoc", { level: "store", store: row.store.slug }), search }}>
      {row.store.name}
    </Link>
  );

  return (
    <DataCard title={single ? "Farmacia" : "Pe farmacii"} subtitle={subtitle} query={query}>
      {(data) => (
        <div className={styles.scroll}>
          <table className={styles.table}>
            <caption className="visually-hidden">Stocul fiecărei farmacii</caption>
            <thead>
              <tr>
                <th scope="col">Farmacie</th>
                {STOCK_STATUSES.map((status) => (
                  <th key={status} scope="col" className={styles.number}>
                    {STATUS_LABEL[status]}
                  </th>
                ))}
                <th scope="col" className={styles.number}>
                  Zile de marfă
                  <span className={styles.unit}>mediana</span>
                </th>
                <th scope="col" className={styles.number}>
                  Zile fără stoc
                  <span className={styles.unit}>% din zilele produselor</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {!single && <StoreRow row={data.total} label={<strong>{data.total.store.name}</strong>} isTotal />}
              {data.rows.map((row) => (
                <StoreRow key={row.store.slug} row={row} label={single ? row.store.name : storeCell(row)} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DataCard>
  );
}

function StoreRow({ row, label, isTotal = false }: { row: StockStoreRow; label: React.ReactNode; isTotal?: boolean }) {
  return (
    <tr data-total={isTotal}>
      <th scope="row">
        {label}
        {row.store_status === "closed" && <span className={styles.unit}>închisă, fără stoc</span>}
      </th>
      {STOCK_STATUSES.map((status) => (
        <td key={status} className={styles.number} data-status={row.counts && row.counts[status] > 0 ? status : undefined}>
          {row.counts ? formatInt(row.counts[status]) : "—"}
        </td>
      ))}
      <td className={styles.number}>{formatDays(row.median_cover_days)}</td>
      <td className={styles.number}>
        {formatInt(row.out_of_stock_days)}
        <span className={styles.unit}>{formatPct(row.out_of_stock_pct)}</span>
      </td>
    </tr>
  );
}

function StockProductsCard({ resolved, months, category }: Props) {
  const [searchParams, setSearchParams] = useSearchParams();
  const statuses = parseStatuses(searchParams.get(STATUS_PARAM));
  const page = parsePage(searchParams.get(PAGE_PARAM));
  const query = useAnalysis<StockProducts>("stock/products", resolved.scope, months, {
    category: category?.slug ?? null,
    status: statusesParam(statuses),
    page,
  });
  const single = resolved.scope.level === "store";

  const update = (changes: Record<string, string | null>) =>
    setSearchParams((current) => {
      const updated = new URLSearchParams(current);
      for (const [key, value] of Object.entries(changes)) {
        if (value === null) updated.delete(key);
        else updated.set(key, value);
      }
      return updated;
    });
  const pickStatus = (status: StockStatus) =>
    update({ [STATUS_PARAM]: statusesParam(toggleStatus(statuses, status)), [PAGE_PARAM]: null });
  const goToPage = (next: number) => update({ [PAGE_PARAM]: next > 1 ? String(next) : null });

  const counts = query.data?.counts;
  const controls = (
    <div className={styles.chips} role="group" aria-label="Stările afișate">
      {STOCK_STATUSES.map((status) => (
        <button
          key={status}
          type="button"
          className={styles.chip}
          data-status={status}
          aria-pressed={statuses.includes(status)}
          onClick={() => pickStatus(status)}
        >
          <span aria-hidden="true">{STATUS_MARK[status]}</span> {STATUS_LABEL[status]}{" "}
          <b>{counts ? formatInt(counts[status]) : ""}</b>
        </button>
      ))}
    </div>
  );

  return (
    <DataCard
      title={category ? `Produse din ${category.name}` : "Produse"}
      subtitle="Cele mai urgente întâi: lipsă, apoi puțin, fiecare de la cele mai puține zile de marfă."
      query={query}
      controls={controls}
    >
      {(data) =>
        data.rows.length === 0 ? (
          <p className={styles.empty}>
            {resolved.store?.status === "closed"
              ? "Farmacia e închisă și nu mai are stoc."
              : "Niciun produs nu are stările alese."}
          </p>
        ) : (
          <>
            <div className={styles.scroll}>
              <table className={styles.table}>
                <caption className="visually-hidden">Stocul produselor, pagina {data.page}</caption>
                <thead>
                  <tr>
                    {!single && <th scope="col">Farmacie</th>}
                    <th scope="col">Produs</th>
                    <th scope="col" className={styles.number}>Stoc</th>
                    <th scope="col" className={styles.number}>Vânzare pe zi</th>
                    <th scope="col" className={styles.number}>Zile de marfă</th>
                    <th scope="col" className={styles.number}>
                      Zile fără stoc
                      <span className={styles.unit}>în perioadă</span>
                    </th>
                    <th scope="col" className={styles.number}>
                      Cerere pe zi
                      <span className={styles.unit}>în {shortMonthName(data.season_month)}</span>
                    </th>
                    <th scope="col" className={styles.number}>Ciclu de livrare</th>
                    <th scope="col" className={styles.number}>Stoc recomandat</th>
                    <th scope="col">Stare</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((row) => (
                    <tr key={`${row.store.slug}-${row.product}`}>
                      {!single && <td className={styles.text}>{row.store.name}</td>}
                      <th scope="row">
                        {row.product}
                        <span className={styles.unit}>{row.subcategory}</span>
                      </th>
                      <td className={styles.number}>{formatInt(row.stock)}</td>
                      <td className={styles.number}>{formatFixed(row.per_day, 2)}</td>
                      <td className={styles.number}>{formatDays(row.cover_days)}</td>
                      <td className={styles.number}>{formatInt(row.out_of_stock_days)}</td>
                      <td className={styles.number}>{formatFixed(row.demand_per_day, 2)}</td>
                      <td className={styles.number}>
                        {formatFixed(row.cycle_days, 0)} zile
                        {row.cycle_is_store_median && (
                          <span className={styles.unit} title="Prea puține livrări: mediana farmaciei">
                            mediana farmaciei
                          </span>
                        )}
                      </td>
                      <td className={styles.number}>{formatInt(row.recommended)}</td>
                      <td>
                        <StatusBadge status={row.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className={styles.footnote}>
              {formatInt(data.total_rows)} produse · {data.safety_days} zile de siguranță în stocul recomandat
            </p>
            <Pager page={data.page} pages={data.pages} onPage={goToPage} />
          </>
        )
      }
    </DataCard>
  );
}
