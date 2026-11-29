import { useEffect, useRef } from "react";

import styles from "./Modal.module.css";

interface Props {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}

/** A dialog over the page. Closes with Esc, the close button or a click outside it. */
export function Modal({ title, onClose, children }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  const closeOnBackdrop = (event: React.MouseEvent<HTMLDialogElement>) => {
    // The dialog element itself is the backdrop; its content sits in the inner box.
    if (event.target === dialogRef.current) onClose();
  };

  return (
    <dialog ref={dialogRef} className={styles.dialog} aria-label={title} onClose={onClose} onClick={closeOnBackdrop}>
      <div className={styles.box}>
        <header className={styles.header}>
          <h2 className={styles.title}>{title}</h2>
          <button type="button" className={styles.close} onClick={onClose} aria-label="Închide">
            ✕
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
