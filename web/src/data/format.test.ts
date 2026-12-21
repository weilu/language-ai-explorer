import { describe, expect, it } from "vitest";

import { POPULATION_STATUS_TEXT, TIER_LABEL, formatCount, formatShare } from "./format";
import type { PopulationStatus, Tier } from "./types";

describe("formatting", () => {
  it("formats shares and counts, with a dash for missing values", () => {
    expect(formatShare(null)).toBe("—");
    expect(formatShare(0.635)).toBe("64%");
    expect(formatCount(null)).toBe("—");
    expect(formatCount(1_472_000)).toBe("1.5M");
    expect(formatCount(950)).toBe("950");
  });

  it("has a label for every tier, and unknown never reads as extreme-low", () => {
    const tiers: Tier[] = ["very_low", "low", "medium", "high", "unknown"];
    expect(tiers.map((t) => TIER_LABEL[t])).toEqual(["Extreme-low", "Low", "Mid", "High", "No measurement"]);
  });

  it("explains every census status the pipeline can emit", () => {
    const statuses: PopulationStatus[] = [
      "available", "partial", "low_coverage", "not_mutually_exclusive", "combined_categories",
      "not_person_count", "subgroup_only", "inconsistent_counts",
    ];
    for (const status of statuses) expect(POPULATION_STATUS_TEXT[status]).toMatch(/\w{3,}/);
  });
});
