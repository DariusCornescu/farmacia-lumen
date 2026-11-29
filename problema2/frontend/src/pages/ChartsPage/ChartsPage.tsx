import { useLocation, useNavigate } from "react-router-dom";

import { PageShell } from "../../components/PageShell";
import { ScopeKpis } from "../../components/ScopeKpis";
import { ScopeSteps } from "../../components/ScopeSteps";
import { COUNTRY, pagePath, type Scope } from "../../lib/routes";
import { useDocumentTitle } from "../../lib/useDocumentTitle";
import { useAppMeta } from "../../state/MetaContext";
import { CATEGORY_PARAM, useCategory } from "../../state/useCategory";
import { usePeriod } from "../../state/usePeriod";
import { useScope } from "../../state/useScope";
import type { ChartFilters } from "./chartFilters";
import styles from "./ChartsPage.module.css";
import { MonthlyChart, RevenueChart } from "./MonthlyCharts";
import { AttainmentChart, CategoryChart, TopProductsChart } from "./RankedCharts";

/** Charts page: filters on top, the four indicators, then a grid of chart cards. */
export function ChartsPage() {
  const meta = useAppMeta();
  const resolved = useScope(meta);
  const { period } = usePeriod(meta);
  const { category, setCategory } = useCategory(meta);
  const location = useLocation();
  const navigate = useNavigate();

  useDocumentTitle("Grafice", resolved.store?.name ?? resolved.county?.name);

  const goTo = (scope: Scope) => navigate({ pathname: pagePath("grafice", scope), search: location.search });
  // One navigation clears both the scope and the category, so neither is left behind.
  const resetFilters = () => {
    const search = new URLSearchParams(location.search);
    search.delete(CATEGORY_PARAM);
    navigate({ pathname: pagePath("grafice", COUNTRY), search: search.toString() });
  };
  const filters: ChartFilters = { scope: resolved.scope, months: period.length, category };

  return (
    <PageShell page="grafice" title="Grafice" resolved={resolved}>
      <ScopeSteps
        meta={meta}
        resolved={resolved}
        category={category}
        onScopeChange={goTo}
        onCategoryChange={setCategory}
        onReset={resetFilters}
      />
      <ScopeKpis scope={resolved.scope} months={period.length} />
      {category && (
        <p className={styles.note}>
          Graficele arată doar categoria <strong>{category.name}</strong>. Indicatorii de sus și targetul arată toate
          categoriile, pentru că targetul nu e împărțit pe categorii.
        </p>
      )}
      {resolved.store?.status === "closed" && (
        <p className={styles.note}>
          Farmacia <strong>{resolved.store.name}</strong> este închisă. Dacă perioada aleasă e de după închidere, graficele
          rămân goale; alege 6 sau 18 luni ca să vezi lunile în care a funcționat.
        </p>
      )}
      <div className={styles.grid}>
        <RevenueChart filters={filters} />
        <MonthlyChart kind="margin" filters={filters} />
        <MonthlyChart kind="receipts" filters={filters} />
        <MonthlyChart kind="basket" filters={filters} />
        <MonthlyChart kind="units" filters={filters} />
        <CategoryChart filters={filters} />
        <AttainmentChart filters={filters} />
        <TopProductsChart filters={filters} />
      </div>
    </PageShell>
  );
}
