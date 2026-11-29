import styles from "./StatusMessage.module.css";

interface Props {
  title: string;
  children?: React.ReactNode;
  action?: React.ReactNode;
  kind?: "info" | "error";
}

/** A calm, centered message for loading, empty and error states. */
export function StatusMessage({ title, children, action, kind = "info" }: Props) {
  return (
    <div className={styles.box} role={kind === "error" ? "alert" : "status"}>
      <p className={styles.title}>{title}</p>
      {children && <p className={styles.text}>{children}</p>}
      {action}
    </div>
  );
}
