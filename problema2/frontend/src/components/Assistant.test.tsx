import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Meta } from "../api/types";
import { MetaProvider } from "../state/MetaContext";
import { Assistant } from "./Assistant";

const meta: Meta = {
  data_start: "2025-05-01",
  data_end: "2026-10-31",
  months: [],
  periods: [{ length: 6, months: ["2026-05", "2026-10"], comparison_months: null }],
  default_period: 6,
  counties: [{ slug: "cluj", name: "Cluj", store_count: 2 }],
  stores: [],
  categories: [],
};

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <MetaProvider value={meta}>
          <Routes>
            <Route path="analize/:section/judet/:county" element={<Assistant />} />
            <Route path="*" element={<Assistant />} />
          </Routes>
        </MetaProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function respondWith(status: number, body: unknown) {
  // A new Response per call: a body can only be read once.
  const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe("Assistant", () => {
  it("sends the question with the page, section, level and period from the address", async () => {
    const fetchMock = respondWith(200, { answer: "Cluj Mărăști are 14 produse lipsă." });
    renderAt("/analize/stoc/judet/cluj");

    fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));
    expect(screen.getByText("Analize · Stoc · Cluj · 6 luni")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Întrebarea ta"), { target: { value: "Ce lipsește?" } });
    fireEvent.click(screen.getByRole("button", { name: "Trimite" }));

    expect(await screen.findByText("Cluj Mărăști are 14 produse lipsă.")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/assistant");
    expect(JSON.parse(init.body)).toEqual({
      page: "analize",
      section: "stoc",
      county: "cluj",
      store: null,
      months: 6,
      question: "Ce lipsește?",
      history: [],
    });
  });

  it("forwards active page filters such as stock status and map measure", async () => {
    const fetchMock = respondWith(200, { answer: "Produse cu stoc mare." });
    renderAt("/analize/stoc/judet/cluj?stare=mult");

    fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));
    fireEvent.change(screen.getByLabelText("Întrebarea ta"), { target: { value: "Ce are stoc mare?" } });
    fireEvent.click(screen.getByRole("button", { name: "Trimite" }));

    expect(await screen.findByText("Produse cu stoc mare.")).toBeInTheDocument();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({
      page: "analize",
      section: "stoc",
      statuses: ["mult"],
    });
  });

  it("sends the earlier exchange with a follow-up, and forgets it after a new conversation", async () => {
    const fetchMock = respondWith(200, { answer: "Marja e doar pe categorii." });
    renderAt("/analize/stoc/judet/cluj");
    fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));

    const ask = async (text: string) => {
      fireEvent.change(screen.getByLabelText("Întrebarea ta"), { target: { value: text } });
      fireEvent.click(screen.getByRole("button", { name: "Trimite" }));
      await waitFor(() => expect(screen.queryByText("Caut în cifrele paginii…")).toBeNull());
    };
    const sentHistory = (call: number) => JSON.parse(fetchMock.mock.calls[call][1].body).history;

    await ask("Ce produs are marja cea mai mare?");
    await ask("mai încearcă");
    expect(sentHistory(1)).toEqual([
      {
        page: "analize",
        section: "stoc",
        question: "Ce produs are marja cea mai mare?",
        answer: "Marja e doar pe categorii.",
      },
    ]);

    fireEvent.click(screen.getByRole("button", { name: "Conversație nouă" }));
    expect(screen.queryByText("mai încearcă")).toBeNull();
    await ask("Ce lipsește?");
    expect(sentHistory(2)).toEqual([]);
  });

  it("explains a quota error in plain words", async () => {
    respondWith(429, { detail: "too many questions, try again in a minute" });
    renderAt("/harta");

    fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));
    fireEvent.click(screen.getByRole("button", { name: "Care județ are cel mai mare venit?" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("multe întrebări");
  });

  it("keeps the send button off until the question has three characters", () => {
    renderAt("/harta");
    fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));
    expect(screen.getByRole("button", { name: "Trimite" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Întrebarea ta"), { target: { value: "ab" } });
    expect(screen.getByRole("button", { name: "Trimite" })).toBeDisabled();
  });

  it("closes with Escape without bubbling to window, restores focus, and stays hidden on unknown address", () => {
    const windowListener = vi.fn();
    window.addEventListener("keydown", windowListener);
    try {
      const { unmount } = renderAt("/harta");
      fireEvent.click(screen.getByRole("button", { name: "Întreabă despre pagină" }));
      fireEvent.keyDown(screen.getByLabelText("Întrebarea ta"), { key: "Escape" });
      const launcher = screen.getByRole("button", { name: "Întreabă despre pagină" });
      expect(launcher).toBeInTheDocument();
      expect(launcher).toHaveFocus();
      expect(windowListener).not.toHaveBeenCalled();
      unmount();

      renderAt("/nimic");
      expect(screen.queryByRole("button", { name: "Întreabă despre pagină" })).toBeNull();
    } finally {
      window.removeEventListener("keydown", windowListener);
    }
  });
});
