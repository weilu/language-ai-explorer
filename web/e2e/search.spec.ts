import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("#/");
});

test("finds a language by partial ISO code and opens it from the keyboard", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khm");
  await expect(page.getByRole("listbox").getByRole("option", { name: /Central Khmer/ })).toBeVisible();
  await search.press("ArrowDown");
  await search.press("Enter");
  await expect(page).toHaveURL(/#\/language\/cent1989$/);
});

test("finds a country by ISO3 code", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("KHM");
  await expect(page.getByRole("listbox").getByRole("option", { name: /Cambodia/ })).toBeVisible();
});

test("Escape closes the results and announces the count", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khmer");
  await expect(page.getByRole("status")).toContainText(/\d+ results?/);
  await search.press("Escape");
  await expect(page.getByRole("listbox")).toBeHidden();
});
