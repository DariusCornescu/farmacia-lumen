import { useSummary } from "../api/hooks";
import type { Scope } from "../lib/routes";
import { KpiRow } from "./KpiRow";
import { StatusMessage } from "./StatusMessage";

/** Loads and shows the four indicators for a scope and period. */
export function ScopeKpis({ scope, months }: { scope: Scope; months: number }) {
  const summary = useSummary(scope, months);
  if (summary.isPending) return <StatusMessage title="Se încarcă indicatorii…" />;
  if (summary.isError) {
    return (
      <StatusMessage
        kind="error"
        title="Indicatorii nu au putut fi încărcați"
        action={
          <button type="button" onClick={() => summary.refetch()}>
            Încearcă din nou
          </button>
        }
      >
        Verifică dacă serverul API rulează.
      </StatusMessage>
    );
  }
  return <KpiRow kpis={summary.data.kpis} />;
}
