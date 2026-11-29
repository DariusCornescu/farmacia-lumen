import { Outlet } from "react-router-dom";

import { Header } from "./Header";
import styles from "./Layout.module.css";

/** Header on top, the current page below. */
export function Layout() {
  return (
    <>
      <a href="#continut" className="skip-link">
        Sari la conținut
      </a>
      <Header />
      <main id="continut" className={styles.main}>
        <Outlet />
      </main>
    </>
  );
}
