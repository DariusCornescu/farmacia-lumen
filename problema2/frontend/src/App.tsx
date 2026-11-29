import { useMeta } from "./api/hooks";
import { StatusMessage } from "./components/StatusMessage";
import { AppRoutes } from "./routes";
import { MetaProvider } from "./state/MetaContext";

/** Loads the selector lists once, then shows the routed pages. */
export function App() {
  const meta = useMeta();

  if (meta.isPending) {
    return (
      <div style={{ padding: "var(--space-7) var(--space-5)" }}>
        <StatusMessage title="Se încarcă Farmacia Lumen…" />
      </div>
    );
  }
  if (meta.isError) {
    return (
      <div style={{ padding: "var(--space-7) var(--space-5)" }}>
        <StatusMessage
          kind="error"
          title="Nu am putut încărca datele"
          action={
            <button type="button" onClick={() => meta.refetch()}>
              Încearcă din nou
            </button>
          }
        >
          Verifică dacă serverul API rulează pe portul 8000, apoi încearcă din nou.
        </StatusMessage>
      </div>
    );
  }
  return (
    <MetaProvider value={meta.data}>
      <AppRoutes />
    </MetaProvider>
  );
}
