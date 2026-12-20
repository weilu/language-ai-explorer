import { TIERS } from "./format";
import type { Bundle, Language, Tier } from "./types";

export interface Filters {
  region?: string;
  country?: string;
  tier?: Tier;
  family?: string;
}

const KEYS = ["region", "country", "tier", "family"] as const;

export function parseFilters(params: URLSearchParams): Filters {
  const filters: Filters = {};
  for (const key of KEYS) {
    const value = params.get(key);
    if (!value) continue;
    if (key === "tier") {
      if ((TIERS as string[]).includes(value)) filters.tier = value as Tier;
    } else {
      filters[key] = value;
    }
  }
  return filters;
}

export function toParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of KEYS) {
    const value = filters[key];
    if (value) params.set(key, value);
  }
  return params;
}

export function hasFilters(filters: Filters): boolean {
  return KEYS.some((key) => Boolean(filters[key]));
}

export function applyFilters(bundle: Bundle, filters: Filters): Language[] {
  const regionCountries = filters.region
    ? new Set(bundle.countries.filter((c) => c.region_code === filters.region).map((c) => c.key))
    : null;
  return bundle.languages.filter(
    (l) =>
      (!regionCountries || l.countries.some((c) => regionCountries.has(c))) &&
      (!filters.country || l.countries.includes(filters.country)) &&
      (!filters.tier || l.tier === filters.tier) &&
      (!filters.family || l.family === filters.family),
  );
}
