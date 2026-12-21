import { expect, test } from "@playwright/test";

import { fixtureData } from "./helpers";

test("country page reports the census share with its year and coverage", async ({ page, request }) => {
  const { countries } = await fixtureData(request);
  const khm = countries.find((c) => c.key === "KHM")!.population!;
  await page.goto("#/country/KHM");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Cambodia");
  const census = page.getByRole("region", { name: "Population whose census language is low-resource" });
  await expect(census).toContainText(`${Math.round(khm.share_low_or_very_low! * 100)}%`);
  await expect(census).toContainText("2019");
  await expect(census).toContainText(`${Math.round(khm.coverage! * 100)}% of people matched`);
});

test("country page explains, without a number, why a census share is withheld", async ({ page }) => {
  await page.goto("#/country/CAN");
  const census = page.getByRole("region", { name: "Population whose census language is low-resource" });
  await expect(census).toContainText("counts people once per language they report");
  await expect(census.getByTestId("census-share")).toHaveCount(0);
  await expect(census).toContainText("randomly rounded");
});

test("region page counts each language once", async ({ page, request }) => {
  const regions = await request.get("data/regions.json").then((r) => r.json());
  const nac = regions.find((r: { key: string }) => r.key === "NAC");
  await page.goto("#/region/NAC");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("North America");
  await expect(page.getByRole("group", { name: "Living languages" })).toContainText(String(nac.languages_total));
});

test("countries directory links to country pages", async ({ page }) => {
  await page.goto("#/countries");
  await page.getByRole("link", { name: "Cambodia" }).click();
  await expect(page).toHaveURL(/#\/country\/KHM$/);
});

test("unknown country codes show a not-found page", async ({ page }) => {
  await page.goto("#/country/ZZZ");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Country not found");
});

test("census percentages say who they leave out", async ({ page }) => {
  await page.goto("#/country/KHM");
  await expect(page.getByText("of people with a stated language in the 2019 census")).toBeVisible();
});

test("a single unplotted language is counted in the singular", async ({ page }) => {
  await page.goto("#/country/KHM");
  await expect(page.getByTestId("not-plotted")).toContainText("1 language not plotted");
});

test("a single well-resourced language is described in the singular", async ({ page }) => {
  await page.goto("#/country/KHM");
  await expect(page.getByRole("region", { name: "Most languages, few speakers" })).toContainText("1 medium- or high-resource language accounts for");
});
