import { Link } from "react-router-dom";

import { ANALYSES_SECTIONS, pagePath, type AnalysesSection, type Scope } from "../../lib/routes";
import styles from "./SectionNav.module.css";

interface Props {
  current: AnalysesSection;
  scope: Scope;
  /** Query string kept on the links: the period only. */
  search: string;
}

/** Links to the sections of the analyses page. Moving between sections keeps the scope and period. */
export function SectionNav({ current, scope, search }: Props) {
  return (
    <nav className={styles.nav} aria-label="Secțiuni">
      {ANALYSES_SECTIONS.map((section) => (
        <Link
          key={section.id}
          to={{ pathname: pagePath(`analize/${section.id}`, scope), search }}
          className={styles.link}
          aria-current={section.id === current ? "page" : undefined}
        >
          {section.label}
        </Link>
      ))}
    </nav>
  );
}
