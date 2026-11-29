import { Link, useLocation, useParams } from "react-router-dom";

import { PAGES, pagePath, periodSearch, scopeFromParams, type Page } from "../lib/routes";
import { useAppMeta } from "../state/MetaContext";
import { usePeriod } from "../state/usePeriod";
import { useTheme } from "../state/useTheme";
import styles from "./Header.module.css";
import { PeriodSelector } from "./PeriodSelector";
import { ThemeToggle } from "./ThemeToggle";

function currentPage(pathname: string): Page | null {
  const first = pathname.split("/")[1];
  return PAGES.find((page) => page.id === first)?.id ?? null;
}

/** App header: brand, page tabs and the period selector. Tabs keep the current scope and period. */
export function Header() {
  const meta = useAppMeta();
  const location = useLocation();
  const scope = scopeFromParams(useParams<{ county?: string; store?: string }>());
  const { period, setPeriod } = usePeriod(meta);
  const { theme, toggleTheme } = useTheme();

  const active = currentPage(location.pathname);
  const search = periodSearch(location.search);
  const countyOfStore = (slug: string) => meta.stores.find((s) => s.slug === slug)?.county_slug;

  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link to={{ pathname: "/harta", search }} className={styles.brand}>
          <span className={styles.mark} aria-hidden="true" />
          Farmacia Lumen
        </Link>

        <nav className={styles.tabs} aria-label="Pagini">
          {PAGES.map((page) => (
            <Link
              key={page.id}
              to={{ pathname: pagePath(page.id, scope, countyOfStore), search }}
              className={styles.tab}
              aria-current={page.id === active ? "page" : undefined}
            >
              {page.label}
            </Link>
          ))}
        </nav>

        <div className={styles.controls}>
          <PeriodSelector periods={meta.periods} selected={period} onSelect={setPeriod} />
          <ThemeToggle theme={theme} onToggle={toggleTheme} />
        </div>
      </div>
    </header>
  );
}
