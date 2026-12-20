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

test("Enter does nothing once the results have been dismissed", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khmer");
  await search.press("Escape");
  await search.press("Enter");
  await expect(page).not.toHaveURL(/#\/language\//);
});

test("arrow keys reopen the results after leaving and returning", async ({ page }) => {
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("khmer");
  await search.press("Tab");
  await search.focus();
  await search.press("ArrowUp");
  await expect(page.getByRole("listbox")).toBeVisible();
  await expect(search).toHaveAttribute("aria-activedescendant", /opt-0$/);
});

test("the highlighted option stays scrolled into view", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 400 });
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  await search.fill("a");
  const options = page.getByRole("listbox").getByRole("option");
  const count = await options.count();
  const listbox = page.getByRole("listbox");
  const overflowing = await listbox.evaluate((el) => el.scrollHeight > el.clientHeight);
  expect(overflowing).toBe(true);
  for (let i = 0; i < count; i += 1) await search.press("ArrowDown");
  const list = (await listbox.boundingBox())!;
  const last = (await options.nth(count - 1).boundingBox())!;
  expect(last.y + last.height).toBeLessThanOrEqual(list.y + list.height + 1);
});
