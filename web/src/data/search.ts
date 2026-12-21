import type { Bundle } from "./types";

export type SearchKind = "language" | "country" | "region";

export interface SearchItem {
  kind: SearchKind;
  key: string;
  label: string;
  codes: string[];
}

export const MAX_RESULTS = 12;
const KIND_ORDER: Record<SearchKind, number> = { language: 0, country: 1, region: 2 };

export function buildSearchItems(bundle: Bundle): SearchItem[] {
  return [
    ...bundle.languages.map((l) => ({ kind: "language" as const, key: l.key, label: l.name, codes: [l.iso ?? "", l.key] })),
    ...bundle.countries.map((c) => ({ kind: "country" as const, key: c.key, label: c.name, codes: [c.iso2, c.key] })),
    ...bundle.regions.map((r) => ({ kind: "region" as const, key: r.key, label: r.name, codes: [r.key] })),
  ];
}

// Lower is better: exact code, then name prefix, then word prefix, then substring.
function rank(item: SearchItem, q: string): number | null {
  if (item.codes.some((code) => code.toLowerCase() === q)) return 0;
  const label = item.label.toLowerCase();
  if (label.startsWith(q)) return 1;
  if (label.split(/[\s(),-]+/).some((word) => word.startsWith(q))) return 2;
  if (label.includes(q)) return 3;
  return null;
}

export function search(items: SearchItem[], query: string): SearchItem[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  return items
    .map((item) => ({ item, score: rank(item, q) }))
    .filter((r): r is { item: SearchItem; score: number } => r.score !== null)
    .sort((a, b) => a.score - b.score || KIND_ORDER[a.item.kind] - KIND_ORDER[b.item.kind]
      || a.item.label.localeCompare(b.item.label))
    .slice(0, MAX_RESULTS)
    .map((r) => r.item);
}

// Countries and regions open as selections on the overview.
export function hrefFor(item: SearchItem): string {
  return item.kind === "language" ? `/language/${item.key}` : `/?${item.kind}=${item.key}`;
}
