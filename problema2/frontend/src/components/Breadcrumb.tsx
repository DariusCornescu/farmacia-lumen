import { Link, useLocation } from "react-router-dom";

import { COUNTRY, pagePath, periodSearch, type PageBase } from "../lib/routes";
import type { ResolvedScope } from "../state/useScope";
import styles from "./Breadcrumb.module.css";

interface Props {
  page: PageBase;
  resolved: ResolvedScope;
  /** Query string to keep on the links. Defaults to the period only. */
  search?: string;
}

interface Crumb {
  label: string;
  path: string;
}

function buildCrumbs(page: PageBase, { county, store }: ResolvedScope): Crumb[] {
  const crumbs: Crumb[] = [{ label: "România", path: pagePath(page, COUNTRY) }];
  if (county) {
    crumbs.push({ label: county.name, path: pagePath(page, { level: "county", county: county.slug }) });
  }
  if (store) {
    crumbs.push({ label: store.name, path: pagePath(page, { level: "store", store: store.slug }) });
  }
  return crumbs;
}

/** Trail România > county > store. Every step but the last is a link. */
export function Breadcrumb({ page, resolved, search }: Props) {
  const location = useLocation();
  const linkSearch = search ?? periodSearch(location.search);
  const crumbs = buildCrumbs(page, resolved);
  return (
    <nav aria-label="Nivel" className={styles.trail}>
      <ol>
        {crumbs.map((crumb, index) => {
          const isLast = index === crumbs.length - 1;
          return (
            <li key={crumb.path}>
              {isLast ? (
                <span aria-current="location">{crumb.label}</span>
              ) : (
                <Link to={{ pathname: crumb.path, search: linkSearch }}>{crumb.label}</Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
