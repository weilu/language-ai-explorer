import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Wait for late-loading content (Plotly, language details) so scans and
// layout checks see the whole page.
async function settled(page: Page, route: string) {
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  if (route === "#/" || route.startsWith("#/?country=")) {
    await expect(page.locator('.chart__canvas[data-ready="true"]')).toBeAttached();
  }
  if (route.startsWith("#/language/")) {
    await expect(page.getByRole("region", { name: "Related languages" })).toBeVisible();
    await page.getByText("Technical details").click();
  }
}

for (const route of ["#/", "#/?country=KHM", "#/language/viet1252", "#/methodology", "#/languages"]) {
  test(`no serious accessibility violations on ${route}`, async ({ page }) => {
    await page.goto(route);
    await settled(page, route);
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
  });
}

test("keyboard-only: search, open a profile, focus lands on its heading", async ({ page }) => {
  await page.goto("#/");
  const search = page.getByRole("combobox", { name: "Search languages, countries and regions" });
  for (let i = 0; i < 10 && !(await search.evaluate((el) => el === document.activeElement)); i += 1) {
    await page.keyboard.press("Tab");
  }
  await expect(search).toBeFocused();
  await page.keyboard.type("vietnamese");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Vietnamese");
});

for (const route of ["#/", "#/language/viet1252", "#/?country=KHM"]) {
  test(`no horizontal scrolling at phone width on ${route}`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(route);
    await settled(page, route);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}
