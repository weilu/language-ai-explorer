import { expect, test } from "@playwright/test";

import { fixtureData, inRegion, living } from "./helpers";

const census = (page: import("@playwright/test").Page) =>
  page.getByRole("region", { name: "Population whose census language is low-resource" });

test("a selected country shows its census share with year and coverage", async ({ page, request }) => {
  const { countries } = await fixtureData(request);
  const khm = countries.find((c) => c.key === "KHM")!.population!;
  await page.goto("#/?country=KHM");
  await expect(census(page)).toContainText(`${Math.round(khm.share_low_or_very_low! * 100)}%`);
  await expect(census(page)).toContainText("2019");
  await expect(census(page)).toContainText(`${Math.round(khm.coverage! * 100)}% of people matched`);
  await expect(page.getByText("of people with a stated language in the 2019 census").first()).toBeVisible();
});

test("a withheld census share is explained without a number", async ({ page }) => {
  await page.goto("#/?country=CAN");
  await expect(census(page)).toContainText("counts people once per language they report");
  await expect(census(page).getByTestId("census-share")).toHaveCount(0);
  await expect(census(page)).toContainText("randomly rounded");
});

test("old country and region links open the overview with that selection", async ({ page, request }) => {
  const regions = await request.get("data/regions.json").then((r) => r.json());
  const nac = regions.find((r: { key: string }) => r.key === "NAC");
  await page.goto("#/region/NAC");
  await expect(page).toHaveURL(/#\/\?region=NAC$/);
  await expect(living(page)).toContainText(String(nac.languages_total));
  await page.goto("#/country/KHM");
  await expect(page).toHaveURL(/#\/\?country=KHM$/);
  await page.goto("#/countries");
  await expect(page).toHaveURL(/#\/$/);
});

test("unknown country codes show a not-found page", async ({ page }) => {
  await page.goto("#/country/ZZZ");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Country not found");
});

test("a single unplotted language is counted in the singular", async ({ page }) => {
  await page.goto("#/?country=KHM");
  await expect(page.getByTestId("not-plotted")).toContainText("1 language not plotted");
});

test("geography tables count measured, low-resource and extreme-low languages like the flow chart", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  const ssf = inRegion(languages, countries, "SSF");
  const measured = ssf.filter((l) => l.plottable);
  const low = measured.filter((l) => l.tier === "low" || l.tier === "very_low");
  const extreme = measured.filter((l) => l.tier === "very_low");
  await page.goto("#/");
  const row = page.getByRole("table", { name: "Regions" }).getByRole("row").filter({ hasText: "Sub-Saharan Africa" });
  await expect(row.getByRole("cell")).toHaveText([
    "Sub-Saharan Africa", String(ssf.length), String(measured.length),
    `${low.length} (${Math.round((100 * low.length) / measured.length)}%)`,
    `${extreme.length} (${Math.round((100 * extreme.length) / measured.length)}%)`,
  ]);
});

test("search opens a country as a selection on the overview", async ({ page }) => {
  await page.goto("#/language/viet1252");
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("KHM");
  await page.getByRole("listbox").getByRole("option", { name: /Cambodia/ }).click();
  await expect(page).toHaveURL(/#\/\?country=KHM$/);
});
