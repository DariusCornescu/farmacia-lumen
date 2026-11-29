import { useAnalysis } from "../../api/hooks";
import type { CampaignResult, MeasureChange, PromotionsAnalysis } from "../../api/types";
import { DataCard } from "../../components/DataCard";
import { formatDate, formatDelta, formatPct } from "../../lib/format";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { direction, extraLei, offerText, verdict } from "./promotionsView";

interface Props {
  resolved: ResolvedScope;
  months: number;
}

/** Promotions: for each campaign, units, revenue and profit of its products against ordinary weeks. */
export function PromotionsSection({ resolved, months }: Props) {
  const query = useAnalysis<PromotionsAnalysis>("promotions", resolved.scope, months);
  const data = query.data;

  return (
    <>
      <p className={styles.question}>Cresc vânzările în timpul unei campanii, și crește odată cu ele și profitul?</p>
      <DataCard
        title="Campaniile din perioadă"
        subtitle={
          data
            ? `Produsele din fiecare campanie, în zilele ei, față de aceleași zile ale săptămânii din cele ${data.baseline_weeks} săptămâni dinainte.`
            : undefined
        }
        query={query}
      >
        {(loaded) =>
          loaded.campaigns.length === 0 ? (
            <p className={styles.empty}>Nicio campanie nu cade în perioada aleasă.</p>
          ) : (
            <div className={styles.scroll}>
              <table className={styles.table}>
                <caption className="visually-hidden">Campaniile față de săptămânile dinainte</caption>
                <thead>
                  <tr>
                    <th scope="col">Campanie</th>
                    <th scope="col" className={styles.number}>Bucăți</th>
                    <th scope="col" className={styles.number}>Venit</th>
                    <th scope="col" className={styles.number}>Profit</th>
                    <th scope="col" className={styles.number}>
                      Profit în plus
                      <span className={styles.unit}>față de săpt. obișnuite</span>
                    </th>
                    <th scope="col" className={styles.number}>
                      Marjă
                      <span className={styles.unit}>campanie / de obicei</span>
                    </th>
                    <th scope="col">Pe scurt</th>
                  </tr>
                </thead>
                <tbody>
                  {loaded.campaigns.map((campaign) => (
                    <CampaignRow key={campaign.name} campaign={campaign} />
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
      </DataCard>
    </>
  );
}

function Change({ change }: { change: MeasureChange }) {
  return (
    <td className={styles.number} data-direction={direction(change)}>
      {formatDelta(change.change_pct)}
    </td>
  );
}

function CampaignRow({ campaign }: { campaign: CampaignResult }) {
  return (
    <tr>
      <th scope="row">
        {campaign.name}
        <span className={styles.unit}>
          {offerText(campaign)} · {formatDate(campaign.start)} – {formatDate(campaign.end)} · {campaign.products} produse
        </span>
      </th>
      <Change change={campaign.units} />
      <Change change={campaign.revenue} />
      <Change change={campaign.profit} />
      <td className={styles.number} data-direction={direction(campaign.profit)}>
        {extraLei(campaign.profit)}
      </td>
      <td className={styles.number}>
        {formatPct(campaign.margin_pct)}
        <span className={styles.unit}>{formatPct(campaign.usual_margin_pct)}</span>
      </td>
      <td className={styles.text}>{verdict(campaign)}</td>
    </tr>
  );
}
