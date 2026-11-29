import { Link, useLocation, useNavigate } from "react-router-dom";

import { PageShell } from "../../components/PageShell";
import { COUNTRY, pagePath } from "../../lib/routes";
import { useDocumentTitle } from "../../lib/useDocumentTitle";
import { useAppMeta } from "../../state/MetaContext";
import { usePeriod } from "../../state/usePeriod";
import { useScope } from "../../state/useScope";
import { CardSplitCard, EnrollmentsCard, InactiveCard } from "./ActivityCards";
import { AgeByCountyCard, AgeCategoryCard, AgeGroupsCard, CustomerKpis } from "./CustomerCards";
import styles from "./CustomersPage.module.css";

/** Customers page: loyalty members for the whole network, or for one county picked from the table. */
export function CustomersPage() {
  const meta = useAppMeta();
  const resolved = useScope(meta);
  const { period } = usePeriod(meta);
  const location = useLocation();
  const navigate = useNavigate();

  useDocumentTitle("Clienți", resolved.county?.name);

  const county = resolved.county?.slug ?? null;
  const openCounty = (slug: string) =>
    navigate({ pathname: pagePath("clienti", { level: "county", county: slug }), search: location.search });

  return (
    <PageShell page="clienti" title="Clienți" resolved={resolved}>
      {county && (
        <Link to={{ pathname: pagePath("clienti", COUNTRY), search: location.search }} className={styles.back}>
          ← Înapoi la toată rețeaua
        </Link>
      )}
      <CustomerKpis county={county} months={period.length} />
      <div className={styles.columns}>
        <AgeGroupsCard county={county} />
        <AgeCategoryCard county={county} months={period.length} />
      </div>
      <div className={styles.pair}>
        <CardSplitCard county={county} months={period.length} />
        <InactiveCard county={county} />
      </div>
      <EnrollmentsCard county={county} months={period.length} />
      {!county && <AgeByCountyCard search={location.search} onSelectCounty={openCounty} />}
    </PageShell>
  );
}
