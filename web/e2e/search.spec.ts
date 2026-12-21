import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("#/");
});

test("finds a country by ISO3 code", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("KHM");
  await expect(page.getByRole("listbox").getByRole("option", { name: /Cambodia/ })).toBeVisible();
});

test("Escape closes the results", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khmer");
  await expect(page.getByRole("listbox")).toBeVisible();
  await search.press("Escape");
  await expect(page.getByRole("listbox")).toBeHidden();
});

test("Enter does nothing once the results have been dismissed", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khmer");
  await search.press("Escape");
  await search.press("Enter");
  await expect(page).not.toHaveURL(/#\/language\//);
});

test("ranks an exact code above name matches", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khm");
  await expect(page.getByRole("listbox").getByRole("option").first()).toContainText("Central Khmer");
  await search.press("Enter");
  await expect(page).toHaveURL(/#\/language\/cent1989$/);
  await expect(search).toHaveValue("");
});

test("arrow keys move through the results before Enter opens one", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("lao");
  const options = page.getByRole("listbox").getByRole("option");
  const second = (await options.nth(1).textContent())!;
  await search.press("ArrowDown");
  await search.press("Enter");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(second.replace(/(Language|Country|Region)$/, ""));
});
