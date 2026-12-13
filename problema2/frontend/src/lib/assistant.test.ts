import { describe, expect, it } from "vitest";

import { ApiError } from "../api/client";
import {
  assistantErrorMessage,
  assistantView,
  BUDGET_SPENT,
  recentHistory,
  suggestedQuestions,
  viewLabel,
} from "./assistant";

describe("assistantView", () => {
  it("reads the page from the address, at any level", () => {
    expect(assistantView("/harta")).toEqual({ page: "harta", section: null });
    expect(assistantView("/grafice/judet/cluj")).toEqual({ page: "grafice", section: null });
    expect(assistantView("/clienti/judet/iasi")).toEqual({ page: "clienti", section: null });
  });

  it("reads the section of the analyses page", () => {
    expect(assistantView("/analize/stoc/farmacie/cluj-marasti")).toEqual({ page: "analize", section: "stoc" });
  });

  it("gives nothing where there is no page to ask about", () => {
    expect(assistantView("/")).toBeNull();
    expect(assistantView("/nimic")).toBeNull();
    expect(assistantView("/analize")).toBeNull();
    expect(assistantView("/analize/salarii")).toBeNull();
  });
});

describe("viewLabel", () => {
  it("names the page and, on analyses, the section", () => {
    expect(viewLabel({ page: "harta", section: null })).toBe("Hartă");
    expect(viewLabel({ page: "analize", section: "promotii" })).toBe("Analize · Promoții");
  });
});

describe("suggestedQuestions", () => {
  it("offers questions for every page and section, adapting map prompts to scope", () => {
    expect(suggestedQuestions({ page: "clienti", section: null })).toHaveLength(2);
    expect(suggestedQuestions({ page: "analize", section: "cos" })).toHaveLength(2);
    expect(suggestedQuestions({ page: "harta", section: null }, "store")[0]).toContain("farmacii");
    expect(suggestedQuestions({ page: "harta", section: null }, "county")[0]).toContain("județ");
  });
});

describe("recentHistory", () => {
  const asked = (question: string, answer?: string) => ({
    page: "harta" as const,
    section: null,
    question,
    answer,
  });

  it("keeps the last three answered exchanges, oldest first", () => {
    const history = recentHistory([asked("1", "a"), asked("2", "b"), asked("3", "c"), asked("4", "d")]);
    expect(history.map((turn) => turn.question)).toEqual(["2", "3", "4"]);
  });

  it("leaves out questions that failed or are still waiting", () => {
    expect(recentHistory([asked("1", "a"), asked("2"), asked("3")])).toEqual([
      { page: "harta", section: null, question: "1", answer: "a" },
    ]);
  });
});

describe("assistantErrorMessage", () => {
  it("tells a quota, a bad question and an outage apart", () => {
    expect(assistantErrorMessage(new ApiError(429, "x"))).toContain("multe întrebări");
    expect(assistantErrorMessage(new ApiError(422, "x"))).toContain("între 3 și 500");
    expect(assistantErrorMessage(new ApiError(503, "x"))).toContain("nu este disponibil");
    expect(assistantErrorMessage(new Error("network"))).toContain("serverul");
  });

  it("says when a question is still running and when the day's budget is spent", () => {
    expect(assistantErrorMessage(new ApiError(409, "x"))).toContain("întrebarea de dinainte");
    expect(assistantErrorMessage(new ApiError(503, BUDGET_SPENT))).toContain("bugetul pentru azi");
  });
});
