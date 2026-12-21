import { describe, expect, it } from "vitest";

import { concentration, populationContrast } from "./story";
import type { Language, Tier } from "./types";

function lang(name: string, tier: Tier, speakers: number, words: number): Language {
  return {
    key: name, name, iso: null, family: "F", tier, words, speakers, opus_pairs: null, plottable: true,
    unplotted_reason: null, countries: [], joshi_class: null, nllb2022_level: null, omt_level: null,
    equate_ai_resources: null,
  };
}

describe("populationContrast", () => {
  it("pairs the most-spoken very low language with the least-spoken medium or high one", () => {
    const pair = populationContrast([
      lang("Wu", "very_low", 83e6, 3e6), lang("Other", "very_low", 1e6, 1e5),
      lang("Estonian", "medium", 1e6, 6e9), lang("Finnish", "medium", 5e6, 2e10), lang("Big", "high", 9e8, 1e12),
    ]);
    expect([pair?.scarce.name, pair?.rich.name]).toEqual(["Wu", "Estonian"]);
  });

  it("accepts a well-resourced language with up to three times the speakers, but no larger", () => {
    const pair = populationContrast([lang("Mende", "very_low", 2.7e6, 4e5), lang("Finnish", "medium", 5.6e6, 2e10)]);
    expect(pair?.rich.name).toBe("Finnish");
  });

  it("has no contrast without a comparable pair", () => {
    expect(populationContrast([lang("Wu", "very_low", 83e6, 3e6), lang("Big", "high", 9e8, 1e12)])).toBeNull();
    expect(populationContrast([lang("Estonian", "medium", 1e6, 6e9)])).toBeNull();
  });
});

describe("concentration", () => {
  it("compares medium and high languages with very low ones by speaker share", () => {
    const c = concentration([lang("a", "very_low", 10, 1), lang("b", "very_low", 10, 1), lang("c", "high", 80, 1e12)]);
    expect(c).toEqual({ wellResourced: 1, wellResourcedShare: 0.8, veryLow: 2, veryLowShare: 0.2 });
  });

  it("is empty when nothing is measured", () => {
    expect(concentration([])).toBeNull();
  });
});
