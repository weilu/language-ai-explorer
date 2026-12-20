import { describe, expect, it } from "vitest";

import { logRange } from "./chart";

describe("logRange", () => {
  it("covers every value with half a decade of padding", () => {
    expect(logRange([160, 5e12])).toEqual([Math.log10(160) - 0.5, Math.log10(5e12) + 0.5]);
  });

  it("falls back to a sensible window with no data", () => {
    expect(logRange([])).toEqual([3, 13]);
  });
});
