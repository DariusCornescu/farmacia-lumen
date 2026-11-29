import { useEffect } from "react";

const APP_NAME = "Farmacia Lumen";

/** Names the browser tab after the page and place, so tabs, history and shared links are recognizable. */
export function useDocumentTitle(...parts: (string | null | undefined)[]): void {
  const title = [...parts.filter(Boolean), APP_NAME].join(" · ");
  useEffect(() => {
    document.title = title;
  }, [title]);
}
