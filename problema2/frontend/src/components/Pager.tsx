import styles from "./Pager.module.css";

interface Props {
  page: number;
  pages: number;
  onPage: (page: number) => void;
}

/** Previous and next buttons with "Pagina X din Y" between them. */
export function Pager({ page, pages, onPage }: Props) {
  if (pages <= 1) return null;
  return (
    <nav className={styles.pager} aria-label="Paginile listei">
      <button type="button" onClick={() => onPage(page - 1)} disabled={page <= 1}>
        ‹ Înapoi
      </button>
      <span aria-live="polite">
        Pagina {page} din {pages}
      </span>
      <button type="button" onClick={() => onPage(page + 1)} disabled={page >= pages}>
        Înainte ›
      </button>
    </nav>
  );
}
