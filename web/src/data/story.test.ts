import { describe, expect, it } from "vitest";

import { pickTransferExample } from "./story";
import type { Language, Tier } from "./types";

function lang(name: string, tier: Tier, speakers: number, words: number): Language {
  return {
    key: name, name, iso: null, macrolanguage: null, family: "F", tier, words, speakers, opus_pairs: null, plottable: true,
    unplotted_reason: null, countries: [], joshi_class: null, nllb2022_level: null, omt_level: null,
    equate_ai_resources: null,
  };
}

describe("pickTransferExample", () => {
  const as = (l: Language, iso: string, macrolanguage: string | null = null) => ({ ...l, iso, macrolanguage });
  const wu = as(lang("Wu", "very_low", 83e6, 3e6), "wuu", "zho");
  const odia = as(lang("Odia", "low", 35e6, 1e8), "ory", "ori");
  const alemannic = as(lang("Alemannic", "low", 7e6, 1e8), "gsw");
  const languages = new Map([wu, odia, alemannic,
    as(lang("Mandarin", "high", 9e8, 1e12), "cmn", "zho"), as(lang("Bengali", "medium", 2e8, 5e10), "ben"),
    as(lang("German", "high", 1e8, 1e12), "deu"), as(lang("Jin", "very_low", 4e7, 1e5), "cjy", "zho"),
  ].map((l) => [l.key, l]));
  const relative = (key: string) => ({ key, name: key, shared_ancestor: "x", depth: 3 });

  it("takes the first candidate with a better-resourced relative, naming the best-resourced one", () => {
    const example = pickTransferExample([odia], { Odia: [relative("Jin"), relative("Bengali")] }, languages);
    expect([example?.language.name, example?.relative?.name, example?.relative?.tier]).toEqual(["Odia", "Bengali", "medium"]);
  });

  it("skips candidates whose macrolanguage has a better-resourced member, whose written standard they usually share", () => {
    const example = pickTransferExample([wu, odia], { Wu: [relative("Mandarin")], Odia: [relative("Bengali")] }, languages);
    expect(example?.language.name).toBe("Odia");
  });

  it("skips known vernaculars of a written standard outside macrolanguages", () => {
    const example = pickTransferExample([alemannic, odia], { Alemannic: [relative("German")], Odia: [relative("Bengali")] }, languages);
    expect(example?.language.name).toBe("Odia");
  });

  it("skips candidates whose close high-resource relative is spoken everywhere they are", () => {
    const picard = { ...as(lang("Picard", "very_low", 7e5, 1e5), "pcd"), countries: ["FRA", "BEL"] };
    const french = { ...as(lang("French", "high", 3e8, 1e12), "fra"), countries: ["FRA", "BEL", "CHE"] };
    const haitian = { ...as(lang("Haitian", "low", 1e7, 1e8), "hat"), countries: ["HTI"] };
    const map = new Map([...languages, [picard.key, picard], [french.key, french], [haitian.key, haitian]]);
    const example = pickTransferExample([picard, haitian], { Picard: [relative("French")], Haitian: [relative("French")] }, map);
    expect([example?.language.name, example?.relative?.name]).toEqual(["Haitian", "French"]);
  });

  it("never falls back to a candidate excluded for its co-territorial high-resource relative", () => {
    const picard = { ...as(lang("Picard", "very_low", 7e5, 1e5), "pcd"), countries: ["FRA"] };
    const french = { ...as(lang("French", "high", 3e8, 1e12), "fra"), countries: ["FRA", "BEL"] };
    const map = new Map([...languages, [picard.key, picard], [french.key, french]]);
    expect(pickTransferExample([picard], { Picard: [relative("French")] }, map)).toBeNull();
  });

  it("falls back to the first eligible candidate with any relatives, without naming one", () => {
    const example = pickTransferExample([wu, odia], { Wu: [relative("Jin")], Odia: [relative("Jin")] }, languages);
    expect([example?.language.name, example?.relative]).toEqual(["Odia", null]);
  });

  it("has no example without relatives", () => {
    expect(pickTransferExample([wu], { Wu: [] }, languages)).toBeNull();
  });
});
