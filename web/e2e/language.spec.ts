import { expect, test } from "@playwright/test";

import { fixtureData, pick } from "./helpers";

test("language profile shows level, speakers caveat, evidence gaps and candidates", async ({ page }) => {
  await page.goto("#/language/viet1252");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Vietnamese");
  await expect(page.getByText("global estimate compiled by BYOL; not a country count")).toBeVisible();
  await expect(page.getByText("No evaluation evidence in this release")).toHaveCount(3);
  const related = page.getByRole("region", { name: "Related languages" });
  await expect(related).toContainText("candidates for investigation, not validated transfer recommendations");
  await expect(related.getByRole("list").getByRole("link", { name: "Muong" })).toBeVisible();
  await pick(related, "Similarity measure", "Syntactic features");
  await expect(related.getByRole("table", { name: "Most similar languages" })).toContainText("shared");
});

test("technical details expand to show sources behind the profile", async ({ page }) => {
  await page.goto("#/language/viet1252");
  await page.getByText("Technical details").click();
  const details = page.getByTestId("technical-details");
  await expect(details).toContainText("Latn");
  await expect(details).toContainText("not comparable to BYOL tiers");
});

test("unknown language keys show a not-found page", async ({ page }) => {
  await page.goto("#/language/zzzz9999");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Language not found");
});

test("a failed detail request offers a retry that recovers", async ({ page }) => {
  await page.route("**/data/lang/viet1252.json", (route) => route.abort());
  await page.goto("#/language/viet1252");
  const retry = page.getByRole("button", { name: "Try again" });
  await expect(retry).toBeVisible();
  await expect(page.getByText(/Check your connection and try again\. Data release test\./)).toBeVisible();
  await page.unroute("**/data/lang/viet1252.json");
  await retry.click();
  await expect(page.getByRole("region", { name: "Related languages" })).toBeVisible();
});

test("English's word count is attributed to BYOL", async ({ page }) => {
  await page.goto("#/language/stan1293");
  await expect(page.getByText(/words of web text \(BYOL, from FineWeb\)/)).toBeVisible();
});

test("the languages page filters by family and level, found by typing", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const family = languages.find((l) => l.countries.includes("KHM"))!.family;
  await page.goto("#/languages");
  await pick(page, "Language family", family, family.slice(0, 4));
  await expect.poll(() => new URLSearchParams(page.url().split("?")[1]).get("family")).toBe(family);
  await pick(page, "Resource level", "Low");
  const expected = languages.filter((l) => l.family === family && l.tier === "low").length;
  await expect(page.getByRole("heading", { name: `${expected} language${expected === 1 ? "" : "s"}` })).toBeVisible();
});
