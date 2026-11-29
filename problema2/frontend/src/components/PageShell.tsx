import { Link, useLocation } from "react-router-dom";

import { COUNTRY, pagePath, periodSearch, type PageBase } from "../lib/routes";
import type { ResolvedScope } from "../state/useScope";
import { Breadcrumb } from "./Breadcrumb";
import styles from "./PageShell.module.css";
import { StatusMessage } from "./StatusMessage";

interface Props {
  page: PageBase;
  title: string;
  resolved: ResolvedScope;
  children: React.ReactNode;
}

function scopeTitle({ county, store }: ResolvedScope): string {
  if (store) return store.name;
  if (county) return county.name;
  return "Toată țara";
}

/** Shown when the URL names a county or store that does not exist. */
export function UnknownScope({ page }: { page: PageBase }) {
  const search = periodSearch(useLocation().search);
  return (
    <StatusMessage
      title="Nu am găsit județul sau farmacia din adresă"
      action={<Link to={{ pathname: pagePath(page, COUNTRY), search }}>Înapoi la toată țara</Link>}
    >
      Verifică linkul sau alege un județ din pagină.
    </StatusMessage>
  );
}

/** Common page frame: breadcrumb and title above the page content. */
export function PageShell({ page, title, resolved, children }: Props) {
  if (!resolved.found) return <UnknownScope page={page} />;
  return (
    <>
      <div className={styles.heading}>
        <Breadcrumb page={page} resolved={resolved} />
        <h1 className={styles.title}>
          {title} <span className={styles.scope}>· {scopeTitle(resolved)}</span>
        </h1>
      </div>
      {children}
    </>
  );
}
