import { useMutation } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";

import { apiPost } from "../api/client";
import type { AssistantAnswer } from "../api/types";
import {
  assistantErrorMessage,
  assistantView,
  HISTORY_TURNS,
  MAX_QUESTION_LENGTH,
  recentHistory,
  suggestedQuestions,
  viewLabel,
  type AssistantTurn,
} from "../lib/assistant";
import { parseStatuses, STATUS_PARAM } from "../pages/AnalysesPage/stockView";
import { useAppMeta } from "../state/MetaContext";
import { useCategory } from "../state/useCategory";
import { useMeasure } from "../state/useMeasure";
import { usePeriod } from "../state/usePeriod";
import { useScope } from "../state/useScope";
import styles from "./Assistant.module.css";

interface Exchange extends Omit<AssistantTurn, "answer"> {
  id: number;
  /** Where the question was asked, e.g. "Analize · Stoc · Cluj · 6 luni". */
  context: string;
  answer?: string;
  error?: string;
}

/**
 * A question box about the page on screen. The answer is written from the figures of that
 * page, at the level and period in the address. The last few exchanges go with each question,
 * so a follow-up such as "try again" works after moving to another page.
 */
export function Assistant() {
  const meta = useAppMeta();
  const view = assistantView(useLocation().pathname);
  const { scope, county, store, found } = useScope(meta);
  const { period } = usePeriod(meta);
  const { measure } = useMeasure();
  const { category } = useCategory(meta);
  const [searchParams] = useSearchParams();

  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const wasOpenRef = useRef(false);
  const titleId = useId();
  const inputId = useId();

  const ask = useMutation({
    mutationFn: (body: object) => apiPost<AssistantAnswer>("/assistant", body),
  });

  useEffect(() => {
    if (open) {
      inputRef.current?.focus();
    } else if (wasOpenRef.current) {
      launcherRef.current?.focus();
    }
    wasOpenRef.current = open;
  }, [open]);

  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [exchanges]);

  if (!view || !found) return null;

  const place = store?.name ?? county?.name ?? "Toată rețeaua";
  const hasCategoryFilter = view.page === "grafice" || (view.page === "analize" && view.section === "stoc");
  const activeCategory = hasCategoryFilter ? category : null;
  const rawStatuses = view.page === "analize" && view.section === "stoc" ? searchParams.get(STATUS_PARAM) : null;
  const stockStatuses = rawStatuses ? parseStatuses(rawStatuses) : null;
  const contextParts = [viewLabel(view), place, ...(activeCategory ? [activeCategory.name] : []), `${period.length} luni`];
  const context = contextParts.join(" · ");
  const trimmed = question.trim();
  const canSend = trimmed.length >= 3 && !ask.isPending;

  const close = () => setOpen(false);

  const send = (text: string) => {
    // One question is in flight at a time, so one past the last id is unique, also after a reset.
    const id = (exchanges.at(-1)?.id ?? -1) + 1;
    const history = recentHistory(exchanges);
    setExchanges((current) => [
      ...current,
      { id, context, page: view.page, section: view.section, question: text },
    ]);
    setQuestion("");
    const settle = (result: Pick<Exchange, "answer" | "error">) =>
      setExchanges((current) => current.map((item) => (item.id === id ? { ...item, ...result } : item)));
    ask.mutate(
      {
        page: view.page,
        section: view.section,
        county: scope.level === "county" ? scope.county : null,
        store: scope.level === "store" ? scope.store : null,
        months: period.length,
        ...(view.page === "harta" ? { measure } : {}),
        ...(activeCategory ? { category: activeCategory.slug } : {}),
        ...(stockStatuses ? { statuses: stockStatuses } : {}),
        question: text,
        history,
      },
      {
        onSuccess: (data) => settle({ answer: data.answer }),
        onError: (error) => settle({ error: assistantErrorMessage(error) }),
      },
    );
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (canSend) send(trimmed);
  };

  const onKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter sends, Shift+Enter makes a new line.
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) send(trimmed);
    }
  };

  if (!open) {
    return (
      <button ref={launcherRef} type="button" className={styles.launcher} onClick={() => setOpen(true)}>
        Întreabă despre pagină
      </button>
    );
  }

  return (
    <section
      className={styles.panel}
      aria-labelledby={titleId}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.stopPropagation();
          close();
        }
      }}
    >
      <header className={styles.header}>
        <div>
          <h2 id={titleId} className={styles.title}>
            Asistent
          </h2>
          <p className={styles.context}>{context}</p>
        </div>
        <div className={styles.actions}>
          {exchanges.length > 0 && (
            <button
              type="button"
              className={styles.reset}
              disabled={ask.isPending}
              onClick={() => {
                setExchanges([]);
                inputRef.current?.focus();
              }}
            >
              Conversație nouă
            </button>
          )}
          <button type="button" className={styles.close} onClick={close} aria-label="Închide asistentul">
            ✕
          </button>
        </div>
      </header>

      <div ref={logRef} className={styles.log} role="log" aria-live="polite" aria-label="Întrebări și răspunsuri">
        {exchanges.length === 0 && (
          <div className={styles.intro}>
            <p>Răspund doar din cifrele acestei pagini, la nivelul și perioada alese.</p>
            <ul className={styles.suggestions}>
              {suggestedQuestions(view, scope.level).map((suggestion) => (
                <li key={suggestion}>
                  <button
                    type="button"
                    className={styles.suggestion}
                    disabled={ask.isPending}
                    onClick={() => send(suggestion)}
                  >
                    {suggestion}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {exchanges.map((item) => (
          <article key={item.id} className={styles.exchange}>
            <p className={styles.exchangeContext}>{item.context}</p>
            <p className={styles.question}>{item.question}</p>
            {item.answer && <p className={styles.answer}>{item.answer}</p>}
            {item.error && (
              <p className={styles.error} role="alert">
                {item.error}
              </p>
            )}
            {!item.answer && !item.error && <p className={styles.pending}>Caut în cifrele paginii…</p>}
          </article>
        ))}
      </div>

      <form className={styles.form} onSubmit={submit}>
        <label htmlFor={inputId} className="visually-hidden">
          Întrebarea ta
        </label>
        <textarea
          id={inputId}
          ref={inputRef}
          className={styles.input}
          rows={2}
          maxLength={MAX_QUESTION_LENGTH}
          placeholder="Scrie o întrebare despre cifrele de pe pagină"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <div className={styles.formRow}>
          <span className={styles.hint}>
            Asistentul ține minte ultimele {HISTORY_TURNS} întrebări, și când schimbi pagina.
          </span>
          <button type="submit" className={styles.send} disabled={!canSend}>
            Trimite
          </button>
        </div>
      </form>
    </section>
  );
}
