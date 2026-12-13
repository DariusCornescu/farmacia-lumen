import type { UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";

import { Modal } from "../Modal";
import type { ChartSize } from "./BarChart";
import styles from "./ChartCard.module.css";

interface Props<T> {
  title: string;
  /** What the numbers are: unit, and anything the reader must know to read the chart. */
  subtitle: string;
  query: UseQueryResult<T>;
  /** True when the loaded data has nothing to show for the current filters. */
  isEmpty: (data: T) => boolean;
  /** Switches that belong to this chart, shown in the card and in the enlarged view. */
  controls?: React.ReactNode;
  children: (data: T, size: ChartSize) => React.ReactNode;
}

/** A card holding one chart. Clicking the chart opens it enlarged in a dialog. */
export function ChartCard<T>({ title, subtitle, query, isEmpty, controls, children }: Props<T>) {
  const [enlarged, setEnlarged] = useState(false);
  const data = query.data;

  const openIfUnselected = () => {
    if (window.getSelection()?.toString()) return;
    setEnlarged(true);
  };

  let body: React.ReactNode;
  if (query.isError) {
    body = (
      <div className={styles.state} role="alert">
        <p>Graficul nu a putut fi încărcat.</p>
        <button type="button" className={styles.retry} onClick={() => query.refetch()}>
          Încearcă din nou
        </button>
      </div>
    );
  } else if (data === undefined) {
    body = <p className={styles.state}>Se încarcă…</p>;
  } else if (isEmpty(data)) {
    body = <p className={styles.state}>Nu există date pentru perioada și filtrele alese.</p>;
  } else {
    body = (
      <div className={styles.chartArea} onClick={openIfUnselected}>
        {children(data, "card")}
      </div>
    );
  }

  return (
    <article className={styles.card}>
      <header className={styles.header}>
        <div>
          <h2 className={styles.title}>{title}</h2>
          <p className={styles.subtitle}>{subtitle}</p>
        </div>
        <div className={styles.actions}>
          {controls}
          {data !== undefined && !query.isError && !isEmpty(data) && (
            <button
              type="button"
              className={styles.enlarge}
              onClick={() => setEnlarged(true)}
              aria-label={`Mărește graficul: ${title}`}
            >
              <span aria-hidden="true">⤢</span> Mărește
            </button>
          )}
        </div>
      </header>
      {body}
      {enlarged && data !== undefined && (
        <Modal title={title} onClose={() => setEnlarged(false)}>
          <div className={styles.modalHeader}>
            <p className={styles.subtitle}>{subtitle}</p>
            {controls}
          </div>
          {children(data, "modal")}
        </Modal>
      )}
    </article>
  );
}
