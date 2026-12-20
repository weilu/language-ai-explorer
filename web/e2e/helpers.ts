import type { APIRequestContext } from "@playwright/test";

import type { Country, Language } from "../src/data/types";

export async function fixtureData(request: APIRequestContext) {
  const [languages, countries] = await Promise.all([
    request.get("data/languages.json").then((r) => r.json() as Promise<Language[]>),
    request.get("data/countries.json").then((r) => r.json() as Promise<Country[]>),
  ]);
  return { languages, countries };
}

export function inRegion(languages: Language[], countries: Country[], region: string): Language[] {
  const members = new Set(countries.filter((c) => c.region_code === region).map((c) => c.key));
  return languages.filter((l) => l.countries.some((c) => members.has(c)));
}
