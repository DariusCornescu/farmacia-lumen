/** What the assistant needs to know about the address, and the wording around it. */

import { ApiError } from "../api/client";
import { ANALYSES_SECTIONS, isAnalysesSection, PAGES, type AnalysesSection, type Page, type ScopeLevel } from "./routes";

/** Same limit as the API (backend/app/schemas.py). */
export const MAX_QUESTION_LENGTH = 500;

export interface AssistantView {
  page: Page;
  section: AnalysesSection | null;
}

/** The page and analyses section an address shows, or null where there is nothing to ask about. */
export function assistantView(pathname: string): AssistantView | null {
  const [, first, second] = pathname.split("/");
  const page = PAGES.find((candidate) => candidate.id === first)?.id;
  if (!page) return null;
  if (page !== "analize") return { page, section: null };
  return isAnalysesSection(second) ? { page, section: second } : null;
}

/** How many earlier exchanges go with a question (same limit as the API). */
export const HISTORY_TURNS = 3;

/** An earlier question and its answer, with the page it was asked on. */
export interface AssistantTurn {
  page: Page;
  section: AnalysesSection | null;
  question: string;
  answer: string;
}

/** The last answered exchanges, oldest first, so a follow-up like "try again" can be understood. */
export function recentHistory(exchanges: Array<Omit<AssistantTurn, "answer"> & { answer?: string }>): AssistantTurn[] {
  return exchanges
    .filter((item): item is AssistantTurn => Boolean(item.answer))
    .slice(-HISTORY_TURNS)
    .map(({ page, section, question, answer }) => ({ page, section, question, answer }));
}

/** "Analize · Stoc", for the line that says what the answer is about. */
export function viewLabel(view: AssistantView): string {
  const page = PAGES.find((candidate) => candidate.id === view.page)?.label ?? view.page;
  const section = ANALYSES_SECTIONS.find((candidate) => candidate.id === view.section)?.label;
  return section ? `${page} · ${section}` : page;
}

const PAGE_QUESTIONS: Record<Exclude<Page, "analize">, string[]> = {
  harta: ["Care județ are cel mai mare venit?", "Cum stăm față de target?"],
  grafice: ["În ce lună a fost venitul cel mai mare?", "Care sunt primele trei produse?"],
  clienti: ["Ce grupă de vârstă cumpără cel mai mult?", "Câți clienți cu card sunt inactivi?"],
};

const SECTION_QUESTIONS: Record<AnalysesSection, string[]> = {
  stoc: ["Ce farmacie are cele mai multe lipsuri?", "Ce produse sunt pe terminate?"],
  promotii: ["Care campanie a adus cel mai mult?", "A existat o campanie fără efect?"],
  sezon: ["Ce categorie depinde cel mai mult de sezon?", "Care e luna de vârf?"],
  cos: ["Care e valoarea medie a coșului?", "Ce produse se cumpără împreună?"],
  // The page has margin and profit per category, not per product.
  produse: ["Ce categorie are marja cea mai mare?", "Câte produse costă sub 25 de lei?"],
  farmacii: ["Care farmacie vinde cel mai mult pe metru pătrat?", "Care farmacie e sub medie?"],
};

const STORE_HARTA_QUESTIONS = [
  "Care este venitul și marja acestei farmacii?",
  "Cum stă această farmacie față de target?",
];

const COUNTY_HARTA_QUESTIONS = [
  "Care farmacie din județ are cel mai mare venit?",
  "Cum stă județul față de target?",
];

/** Two starter questions that the page's figures can answer at the current scope. */
export function suggestedQuestions(view: AssistantView, scopeLevel: ScopeLevel = "country"): string[] {
  if (view.page === "harta") {
    if (scopeLevel === "store") return STORE_HARTA_QUESTIONS;
    if (scopeLevel === "county") return COUNTY_HARTA_QUESTIONS;
  }
  if (view.page === "analize") return view.section ? SECTION_QUESTIONS[view.section] : [];
  return PAGE_QUESTIONS[view.page];
}

/** The API's reason when the day's budget is spent (backend/app/services/assistant/limits.py). */
export const BUDGET_SPENT = "the assistant's daily budget is spent";

/** What to tell the person when a question fails, by the kind of failure. */
export function assistantErrorMessage(error: unknown): string {
  const status = error instanceof ApiError ? error.status : 0;
  if (status === 409) return "Aștept încă răspunsul la întrebarea de dinainte.";
  if (status === 429) return "Ai pus multe întrebări într-un timp scurt. Încearcă din nou puțin mai târziu.";
  if (status === 422) return "Întrebarea trebuie să aibă între 3 și 500 de caractere.";
  if (status === 503 && error instanceof ApiError && error.message === BUDGET_SPENT) {
    return "Asistentul și-a folosit bugetul pentru azi. Revine mâine.";
  }
  if (status === 503) return "Asistentul nu este disponibil acum. Încearcă din nou peste puțin timp.";
  return "Nu am putut trimite întrebarea. Verifică dacă serverul rulează și încearcă din nou.";
}
