import type { Meta, NamedRef } from "../api/types";
import { COUNTRY, type Scope } from "../lib/routes";
import type { ResolvedScope } from "../state/useScope";
import styles from "./ScopeSteps.module.css";

interface Props {
  meta: Meta;
  resolved: ResolvedScope;
  category: NamedRef | null;
  onScopeChange: (scope: Scope) => void;
  onCategoryChange: (slug: string | null) => void;
  /** Clears the scope and the category in one step. */
  onReset: () => void;
  /** False where a view does not split by category. */
  showCategory?: boolean;
}

const ALL = "";
const STATUS_NOTE = { closed: " (închisă)", new: " (deschisă recent)", open: "" } as const;

/** Scope filters chosen in order: county, then a store of that county, then category. */
export function ScopeSteps({
  meta,
  resolved,
  category,
  onScopeChange,
  onCategoryChange,
  onReset,
  showCategory = true,
}: Props) {
  const county = resolved.county;
  const storesInCounty = county ? meta.stores.filter((store) => store.county_slug === county.slug) : [];
  const filtered = resolved.scope.level !== "country" || category !== null;

  const selectCounty = (slug: string) => onScopeChange(slug ? { level: "county", county: slug } : COUNTRY);
  const selectStore = (slug: string) => {
    if (slug) onScopeChange({ level: "store", store: slug });
    else if (county) onScopeChange({ level: "county", county: county.slug });
  };

  return (
    <form className={styles.steps} aria-label="Filtre" onSubmit={(event) => event.preventDefault()}>
      <label className={styles.step}>
        <span className={styles.caption}>
          <span className={styles.number}>1</span> Județ
        </span>
        <select value={county?.slug ?? ALL} onChange={(event) => selectCounty(event.target.value)}>
          <option value={ALL}>Toată țara</option>
          {meta.counties.map((item) => (
            <option key={item.slug} value={item.slug}>
              {item.name}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.step}>
        <span className={styles.caption}>
          <span className={styles.number}>2</span> Farmacie
        </span>
        <select value={resolved.store?.slug ?? ALL} onChange={(event) => selectStore(event.target.value)} disabled={!county}>
          <option value={ALL}>{county ? "Toate farmaciile din județ" : "Alege întâi un județ"}</option>
          {storesInCounty.map((store) => (
            <option key={store.slug} value={store.slug}>
              {store.name}
              {STATUS_NOTE[store.status]}
            </option>
          ))}
        </select>
      </label>

      {showCategory && (
        <label className={styles.step}>
          <span className={styles.caption}>Categorie</span>
          <select value={category?.slug ?? ALL} onChange={(event) => onCategoryChange(event.target.value || null)}>
            <option value={ALL}>Toate categoriile</option>
            {meta.categories.map((item) => (
              <option key={item.slug} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      )}

      {filtered && (
        <button type="button" className={styles.reset} onClick={onReset}>
          Șterge filtrele
        </button>
      )}
    </form>
  );
}
