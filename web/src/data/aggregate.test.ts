import { describe, expect, it } from "vitest";

import { summarise } from "./aggregate";
import { toCsv } from "./csv";
import { applyFilters, parseFilters, toParams } from "./filters";
import type { Bundle, Language, Tier } from "./types";

function lang(key: string, tier: Tier, countries: string[] = [], family = "F"): Language {
  return {
    key, name: key, iso: null, family, tier, words: null, speakers: null, opus_pairs: null, plottable: false,
    unplotted_reason: null, countries, joshi_class: null, nllb2022_level: null, omt_level: null,
    equate_ai_resources: null,
  };
}

describe("summarise", () => {
  it("uses known-tier languages as the denominator, as the pipeline does", () => {
    const s = summarise([lang("a", "low"), lang("b", "very_low"), lang("c", "high"), lang("d", "unknown")]);
    expect([s.total, s.known, s.lowOrVeryLow, s.unknown, s.lowShare]).toEqual([4, 3, 2, 1, 2 / 3]);
    expect(s.tierCounts).toEqual({ very_low: 1, low: 1, medium: 0, high: 1, unknown: 1 });
  });

  it("weights the speaker share by speaker estimates of measured languages only", () => {
    const withSpeakers = (key: string, tier: Tier, speakers: number | null) => ({ ...lang(key, tier), speakers });
    const s = summarise([
      withSpeakers("a", "very_low", 10), withSpeakers("b", "low", 30), withSpeakers("c", "high", 60),
      withSpeakers("d", "low", null), withSpeakers("e", "unknown", 1000),
    ]);
    expect([s.speakerShare, s.speakersMissing]).toEqual([0.4, 1]);
  });

  it("has no share when nothing is measured", () => {
    expect(summarise([lang("d", "unknown")]).lowShare).toBeNull();
    expect(summarise([lang("a", "low")]).speakerShare).toBeNull();
    expect(summarise([]).lowShare).toBeNull();
  });
});

describe("filters", () => {
  const bundle = {
    languages: [lang("a", "low", ["KHM"], "Austroasiatic"), lang("b", "high", ["GBR"]), lang("c", "low", ["NGA"])],
    countries: [
      { key: "KHM", region_code: "EAS" }, { key: "GBR", region_code: "ECS" }, { key: "NGA", region_code: "SSF" },
    ],
  } as unknown as Bundle;

  it("filters by region, country, tier and family together", () => {
    expect(applyFilters(bundle, { region: "EAS" }).map((l) => l.key)).toEqual(["a"]);
    expect(applyFilters(bundle, { tier: "low" }).map((l) => l.key)).toEqual(["a", "c"]);
    expect(applyFilters(bundle, { country: "NGA", tier: "high" })).toEqual([]);
    expect(applyFilters(bundle, { family: "Austroasiatic" }).map((l) => l.key)).toEqual(["a"]);
  });

  it("round-trips through URL parameters and ignores unknown tiers", () => {
    const f = { region: "EAS", tier: "low" as const, family: "Indo-European" };
    expect(parseFilters(toParams(f))).toEqual(f);
    expect(parseFilters(new URLSearchParams("tier=bogus"))).toEqual({});
  });
});

describe("toCsv", () => {
  it("quotes commas, quotes and newlines (RFC 4180)", () => {
    const csv = toCsv([{ name: 'Say "hi", ok', n: 1 }, { name: "two\nlines", n: null }], [
      { key: "name", header: "Name" }, { key: "n", header: "Count" },
    ]);
    expect(csv).toBe('Name,Count\r\n"Say ""hi"", ok",1\r\n"two\nlines",\r\n');
  });
});
