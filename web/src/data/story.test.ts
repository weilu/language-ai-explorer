import { describe, expect, it } from "vitest";

import { pickTransferExample, populationContrast } from "./story";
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

describe("pickTransferExample", () => {
  const wu = lang("Wu", "very_low", 83e6, 3e6);
  const odia = lang("Odia", "low", 35e6, 1e8);
  const tiers = { Wu: "very_low", Odia: "low", Mandarin: "high", Bengali: "medium", Jin: "very_low" } as const;
  const relative = (key: string) => ({ key, name: key, shared_ancestor: "x", depth: 3 });

  it("takes the first candidate with a better-resourced relative, naming the best-resourced one", () => {
    const example = pickTransferExample([wu, odia], {
      Wu: [relative("Jin"), relative("Bengali"), relative("Mandarin")], Odia: [relative("Bengali")],
    }, tiers);
    expect([example?.language.name, example?.relative?.name]).toEqual(["Wu", "Mandarin"]);
  });

  it("falls back to the first candidate with any relatives, without naming one", () => {
    const example = pickTransferExample([wu, odia], { Wu: [], Odia: [relative("Jin")] }, tiers);
    expect([example?.language.name, example?.relative]).toEqual(["Odia", null]);
  });

  it("has no example without relatives", () => {
    expect(pickTransferExample([wu], { Wu: [] }, tiers)).toBeNull();
  });
});
