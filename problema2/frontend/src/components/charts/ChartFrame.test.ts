import { describe, expect, it } from "vitest";

import { frameLayout } from "./ChartFrame";

describe("frameLayout", () => {
  it("keeps the natural size on a wide screen, or before the width is known", () => {
    expect(frameLayout("card", 900, 18)).toMatchObject({ width: 560, scrolls: false });
    expect(frameLayout("card", 0, 18)).toMatchObject({ width: 560, scrolls: false });
  });

  it("draws at screen size on a phone when the months fit", () => {
    expect(frameLayout("card", 340, 6)).toMatchObject({ width: 340, scrolls: false });
  });

  it("scrolls sideways on a phone when the months would get too narrow", () => {
    const layout = frameLayout("modal", 340, 18);
    expect(layout.scrolls).toBe(true);
    expect(layout.width).toBeGreaterThan(340);
  });
});
