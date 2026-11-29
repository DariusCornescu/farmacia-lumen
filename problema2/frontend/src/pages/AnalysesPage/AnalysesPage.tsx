import { useCallback } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { PageShell } from "../../components/PageShell";
import { ScopeSteps } from "../../components/ScopeSteps";
import { StatusMessage } from "../../components/StatusMessage";
import {
  ANALYSES_SECTIONS,
  COUNTRY,
  DEFAULT_ANALYSES_SECTION,
  isAnalysesSection,
  pagePath,
  periodSearch,
  type AnalysesSection,
  type Scope,
} from "../../lib/routes";
import { useDocumentTitle } from "../../lib/useDocumentTitle";
import { useAppMeta } from "../../state/MetaContext";
import { CATEGORY_PARAM, useCategory } from "../../state/useCategory";
import { usePeriod } from "../../state/usePeriod";
import { useScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { BasketSection } from "./BasketSection";
import { ProductsSection } from "./ProductsSection";
import { PromotionsSection } from "./PromotionsSection";
import { SeasonSection } from "./SeasonSection";
import { SectionNav } from "./SectionNav";
import { PAGE_PARAM } from "./stockView";
import { StockSection } from "./StockSection";
import { StoresSection } from "./StoresSection";

/** Analyses page: one section at a time, each with its own address, under the usual scope filters. */
export function AnalysesPage() {
  const { section } = useParams<{ section: string }>();
  if (!isAnalysesSection(section)) return <UnknownSection />;
  return <AnalysesSectionPage section={section} />;
}

function UnknownSection() {
  const search = periodSearch(useLocation().search);
  return (
    <StatusMessage
      title="Secțiunea nu există"
      action={<Link to={{ pathname: `/analize/${DEFAULT_ANALYSES_SECTION}`, search }}>Mergi la analize</Link>}
    >
      Alege o secțiune din pagina de analize.
    </StatusMessage>
  );
}

function AnalysesSectionPage({ section }: { section: AnalysesSection }) {
  const meta = useAppMeta();
  const resolved = useScope(meta);
  const { period } = usePeriod(meta);
  const { category } = useCategory(meta);
  const location = useLocation();
  const navigate = useNavigate();
  const [, setSearchParams] = useSearchParams();
  const base = `analize/${section}` as const;
  const label = ANALYSES_SECTIONS.find((item) => item.id === section)?.label ?? "Analize";

  useDocumentTitle(`Analize · ${label}`, resolved.store?.name ?? resolved.county?.name);

  // A new scope or category starts the lists over from their first page.
  const searchWithout = (...keys: string[]) => {
    const search = new URLSearchParams(location.search);
    keys.forEach((key) => search.delete(key));
    return search.toString();
  };
  const goTo = (scope: Scope) => navigate({ pathname: pagePath(base, scope), search: searchWithout(PAGE_PARAM) });
  const resetFilters = () =>
    navigate({ pathname: pagePath(base, COUNTRY), search: searchWithout(PAGE_PARAM, CATEGORY_PARAM) });
  const setCategory = useCallback(
    (slug: string | null) =>
      setSearchParams((current) => {
        const updated = new URLSearchParams(current);
        updated.delete(PAGE_PARAM);
        if (slug) updated.set(CATEGORY_PARAM, slug);
        else updated.delete(CATEGORY_PARAM);
        return updated;
      }),
    [setSearchParams],
  );

  return (
    <PageShell page={base} title="Analize" resolved={resolved}>
      <SectionNav current={section} scope={resolved.scope} search={periodSearch(location.search)} />
      <ScopeSteps
        meta={meta}
        resolved={resolved}
        category={category}
        onScopeChange={goTo}
        onCategoryChange={setCategory}
        onReset={resetFilters}
        showCategory={section === "stoc"}
      />
      <div className={styles.section}>
        {section === "stoc" && (
          <StockSection resolved={resolved} months={period.length} category={category} />
        )}
        {section === "promotii" && <PromotionsSection resolved={resolved} months={period.length} />}
        {section === "sezon" && <SeasonSection resolved={resolved} months={period.length} />}
        {section === "cos" && <BasketSection resolved={resolved} months={period.length} />}
        {section === "produse" && <ProductsSection resolved={resolved} months={period.length} />}
        {section === "farmacii" && <StoresSection resolved={resolved} months={period.length} />}
      </div>
    </PageShell>
  );
}
