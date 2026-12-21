import { describe, expect, it } from "vitest";

import { logRange, notableLanguages } from "./chart";
import type { Language, Tier } from "./types";

describe("logRange", () => {
  it("covers every value with half a decade of padding", () => {
    expect(logRange([160, 5e12])).toEqual([Math.log10(160) - 0.5, Math.log10(5e12) + 0.5]);
  });

  it("falls back to a sensible window with no data", () => {
    expect(logRange([])).toEqual([3, 13]);
  });
});

function lang(key: string, tier: Tier, speakers: number, words: number): Language {
  return {
    key, name: key, iso: null, macrolanguage: null, family: "F", tier, words, speakers, opus_pairs: null, plottable: true,
    unplotted_reason: null, countries: [], joshi_class: null, nllb2022_level: null, omt_level: null, equate_ai_resources: null,
  };
}

const map = (ls: Language[]) => new Map(ls.map((l) => [l.key, l]));

describe("notableLanguages", () => {
  it("labels the most-spoken languages of each level and the one with most text per speaker", () => {
    const languages = [
      lang("a1", "very_low", 9e7, 1e6), lang("a2", "very_low", 8e7, 1e6), lang("a3", "very_low", 7e7, 1e6), lang("a4", "very_low", 6e7, 1e6),
      lang("b1", "low", 5e7, 1e8), lang("icelandic", "medium", 3e5, 1e10), lang("c1", "medium", 1e8, 1e10),
      lang("unmeasured", "unknown", 1e9, 0),
    ];
    expect(notableLanguages(languages, map(languages)).sort()).toEqual(["a1", "b1", "c1", "icelandic"]);
  });

  it("ignores tiny languages for text per speaker, where a few speakers make the ratio noise", () => {
    const languages = [
      lang("narom", "low", 4e3, 1e8), lang("l1", "low", 1e8, 1e9), lang("l2", "low", 1e7, 1e7), lang("l3", "low", 1e6, 1e5),
      lang("icelandic", "medium", 3e5, 1e10), lang("big", "high", 1e9, 1e13),
    ];
    expect(notableLanguages(languages, map(languages))).not.toContain("narom");
  });

  it("skips a label that would sit on top of one already placed", () => {
    const languages = [lang("first", "low", 1.2e8, 3e8), lang("second", "low", 1e8, 9e8), lang("apart", "low", 1e6, 1e7)];
    expect(notableLanguages(languages, map(languages)).sort()).toEqual(["apart", "first"]);
  });

  it("skips languages whose speakers share a better-resourced written standard, as the opening example does", () => {
    const wu = { ...lang("wu", "very_low", 8e7, 3e6), macrolanguage: "zho" };
    const mandarin = { ...lang("mandarin", "high", 9e8, 1e12), macrolanguage: "zho" };
    const alemannic = { ...lang("alemannic", "low", 7e6, 1e8), iso: "gsw" };
    const odia = lang("odia", "low", 3.5e7, 1e9);
    // Mandarin is outside the view but still marks Wu as sharing its standard.
    const inView = [wu, alemannic, odia];
    expect(notableLanguages(inView, map([...inView, mandarin]))).toEqual(["odia"]);
  });
});
