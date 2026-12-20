import { describe, expect, it } from "vitest";

import { search, type SearchItem } from "./search";

const items: SearchItem[] = [
  { kind: "language", key: "cent1989", label: "Central Khmer", codes: ["khm", "cent1989"] },
  { kind: "language", key: "nort2684", label: "Northern Khmer", codes: ["kxm", "nort2684"] },
  { kind: "country", key: "KHM", label: "Cambodia", codes: ["KH", "KHM"] },
  { kind: "region", key: "EAS", label: "East Asia & Pacific", codes: ["EAS"] },
];

describe("search", () => {
  it("ranks exact code matches before name matches", () => {
    expect(search(items, "khm").map((r) => r.key)).toEqual(["cent1989", "KHM", "nort2684"]);
  });

  it("is case-insensitive and ignores surrounding space", () => {
    expect(search(items, "  CAMBO ").map((r) => r.key)).toEqual(["KHM"]);
  });

  it("returns nothing for blank queries and caps results", () => {
    expect(search(items, "   ")).toEqual([]);
    const many = Array.from({ length: 30 }, (_, i) => ({ kind: "language" as const, key: `k${i}`, label: `Lang ${i}`, codes: [] }));
    expect(search(many, "lang")).toHaveLength(12);
  });
});
