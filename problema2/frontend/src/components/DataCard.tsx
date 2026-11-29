import type { UseQueryResult } from "@tanstack/react-query";

import styles from "./DataCard.module.css";

interface Props<T> {
  title: string;
  subtitle?: string;
  query: UseQueryResult<T>;
  controls?: React.ReactNode;
  children: (data: T) => React.ReactNode;
}

/** A titled card that shows its content once the data is loaded, and a clear message otherwise. */
export function DataCard<T>({ title, subtitle, query, controls, children }: Props<T>) {
  let body: React.ReactNode;
  if (query.isError) {
    body = (
      <div className={styles.state} role="alert">
        <p>Datele nu au putut fi încărcate.</p>
        <button type="button" className={styles.retry} onClick={() => query.refetch()}>
          Încearcă din nou
        </button>
      </div>
    );
  } else if (query.data === undefined) {
    body = <p className={styles.state}>Se încarcă…</p>;
  } else {
    body = children(query.data);
  }
  return (
    <section className={styles.card}>
      <header className={styles.header}>
        <div>
          <h2 className={styles.title}>{title}</h2>
          {subtitle && <p className={styles.subtitle}>{subtitle}</p>}
        </div>
        {controls}
      </header>
      {body}
    </section>
  );
}
