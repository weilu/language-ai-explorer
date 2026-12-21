import type { APIRequestContext, Locator, Page } from "@playwright/test";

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

// Mantine selects render their options in a listbox outside the input, so
// choosing means opening the input, optionally typing, then clicking the option.
export async function pick(scope: Page | Locator, label: string, option: string, typed?: string) {
  const page = "page" in scope ? scope.page() : scope;
  const input = scope.getByRole("combobox", { name: label, exact: true });
  await input.click();
  if (typed !== undefined) await input.fill(typed);
  await page.getByRole("option", { name: option, exact: true }).click();
}

// The flow chart's accessible table carries its counts.
export function living(page: Page): Locator {
  return page.getByRole("table", { name: "Languages by measurement and level" }).getByRole("row")
    .filter({ has: page.getByRole("rowheader", { name: "Living languages", exact: true }) });
}
