import { useState } from "react";
import { Link } from "react-router-dom";

import { useCustomers } from "../../api/hooks";
import type { AgeByCounty, AgeCategoryMix, AgeGroups, AgeMixInsight, CustomerSummary } from "../../api/types";
import { BarList } from "../../components/charts/BarList";
import { DataCard } from "../../components/DataCard";
import { HeatTable } from "../../components/HeatTable";
import { formatInt, formatMonthRange, formatPct } from "../../lib/format";
import { pagePath } from "../../lib/routes";
import styles from "./CustomerCards.module.css";
import { SegmentedControl } from "../../components/SegmentedControl";
import { gapTint } from "../../components/heatTint";
import { ageGroupRows, formatPoints, largestGap, largestShare } from "./customersView";

interface Filters {
  /** County slug, or null for the whole network. */
  county: string | null;
  months: number;
}

/** The four indicators: members, members who never bought, card share of receipts, unknown ages. */
export function CustomerKpis({ county, months }: Filters) {
  const query = useCustomers<CustomerSummary>("summary", { county, months });
  const data = query.data;
  if (query.isError) {
    return (
      <div role="alert" className={styles.kpiError}>
        <p>Indicatorii nu au putut fi încărcați.</p>
        <button type="button" onClick={() => query.refetch()}>
          Încearcă din nou
        </button>
      </div>
    );
  }
  const cards = [
    { label: "Membri cu card", value: formatInt(data?.members), detail: "la sfârșitul datelor" },
    {
      label: "Nu au cumpărat niciodată",
      value: formatInt(data?.never_bought),
      detail: data ? `${formatPct((100 * data.never_bought) / Math.max(data.members, 1))} din membri` : "",
    },
    {
      label: "Bonuri cu card",
      value: formatPct(data?.card_receipt_share_pct),
      detail: data ? `din bonurile din ${formatMonthRange(data.period.months)}` : "",
    },
    {
      label: "Vârstă necunoscută",
      value: formatInt(data?.unknown_age),
      detail: "an de naștere 1900 sau 2008",
    },
  ];
  return (
    <section className={styles.kpis} aria-label="Indicatori">
      {cards.map((card) => (
        <article key={card.label} className={styles.kpi}>
          <h2 className={styles.kpiLabel}>{card.label}</h2>
          <p className={styles.kpiValue}>{card.value}</p>
          <p className={styles.kpiDetail}>{card.detail}</p>
        </article>
      ))}
    </section>
  );
}

/** Members per age group as horizontal bars, with a switch that adds the unknown ages. */
export function AgeGroupsCard({ county }: { county: string | null }) {
  const [includeUnknown, setIncludeUnknown] = useState(false);
  const query = useCustomers<AgeGroups>("age-groups", { county });
  return (
    <DataCard
      title="Grupe de vârstă"
      subtitle={
        includeUnknown
          ? "Număr de membri și procent din toți membrii, inclusiv cei cu vârstă necunoscută."
          : "Număr de membri și procent din membrii cu vârstă cunoscută."
      }
      query={query}
      controls={
        <label className={styles.toggle}>
          <input type="checkbox" checked={includeUnknown} onChange={(event) => setIncludeUnknown(event.target.checked)} />
          Arată și vârsta necunoscută
        </label>
      }
    >
      {(data) => <BarList rows={ageGroupRows(data, includeUnknown)} />}
    </DataCard>
  );
}

function insightSentence(insight: AgeMixInsight): string {
  return (
    `Categoria care desparte cel mai mult grupele este ${insight.category.name}: ` +
    `${formatPct(insight.highest_pct)} din banii grupei ${insight.highest_group}, ` +
    `față de ${formatPct(insight.lowest_pct)} la ${insight.lowest_group}.`
  );
}

/** For each age group, the share of its spend that goes to each category. */
export function AgeCategoryCard({ county, months }: Filters) {
  const query = useCustomers<AgeCategoryMix>("age-category-mix", { county, months });
  return (
    <DataCard
      title="Ce cumpără fiecare grupă de vârstă"
      subtitle="Din banii cheltuiți de o grupă în perioada aleasă, ce parte merge pe fiecare categorie. Fiecare rând însumează 100%. Fără membrii cu vârstă necunoscută."
      query={query}
    >
      {(data) =>
        data.rows.every((row) => row.revenue === 0) ? (
          <p className={styles.empty}>Membrii de aici nu au cumpărături în perioada aleasă.</p>
        ) : (
          <>
            <HeatTable
              caption="Ponderea fiecărei categorii în cheltuielile fiecărei grupe de vârstă"
              rowHeader="Grupă"
              columns={data.categories.map((category) => category.name)}
              rows={data.rows.map((row) => ({ key: row.group, label: `${row.group} ani`, cells: row.shares }))}
              largest={largestShare(data.rows)}
            />
            {data.insight && <p className={styles.insight}>{insightSentence(data.insight)}</p>}
          </>
        )
      }
    </DataCard>
  );
}

interface CountyTableProps {
  /** Query string kept on the links so the period survives. */
  search: string;
  onSelectCounty: (slug: string) => void;
}

type CountyView = "share" | "gap";

const COUNTY_VIEWS: { value: CountyView; label: string }[] = [
  { value: "share", label: "Pondere" },
  { value: "gap", label: "Față de rețea" },
];

const COUNTY_VIEW_SUBTITLE: Record<CountyView, string> = {
  share: "Ce parte din membrii fiecărui județ (cu vârstă cunoscută) e în fiecare grupă.",
  gap: "Cu câte puncte procentuale e fiecare grupă peste (verde) sau sub (albastru) ponderea ei în toată rețeaua.",
};

/** Age mix of every county, as shares or as the gap to the network. Clicking a row opens that county. */
export function AgeByCountyCard({ search, onSelectCounty }: CountyTableProps) {
  const query = useCustomers<AgeByCounty>("age-by-county");
  const [view, setView] = useState<CountyView>("share");
  const gap = view === "gap";
  return (
    <DataCard
      title="Vârstele pe județe"
      subtitle={`${COUNTY_VIEW_SUBTITLE[view]} Click pe un județ ca să vezi doar datele lui.`}
      query={query}
      controls={<SegmentedControl label="Ce arată tabelul" options={COUNTY_VIEWS} value={view} onChange={setView} />}
    >
      {(data) => (
        <HeatTable
          caption={gap ? "Diferența față de rețea pe grupe de vârstă, în fiecare județ" : "Ponderea grupelor de vârstă în fiecare județ"}
          rowHeader="Județ"
          columns={data.groups.map((group, index) =>
            gap ? `${group} ani (rețea ${formatPct(data.network_shares[index])})` : `${group} ani`,
          )}
          trailingHeader="Membri"
          rows={data.rows.map((row) => ({
            key: row.slug,
            label: (
              <Link
                to={{ pathname: pagePath("clienti", { level: "county", county: row.slug }), search }}
                onClick={(event) => event.stopPropagation()}
              >
                {row.name}
              </Link>
            ),
            cells: gap ? row.diff_pp : row.shares,
            trailing: formatInt(row.members),
            onClick: () => onSelectCounty(row.slug),
          }))}
          largest={gap ? largestGap(data.rows) : largestShare(data.rows)}
          {...(gap && { format: formatPoints, tint: gapTint })}
        />
      )}
    </DataCard>
  );
}
