import { expect, test } from "@playwright/test";

for (const width of [1280, 1366]) {
  test(`the header fits on one row at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("#/");
    const title = await page.getByRole("link", { name: "AI Language Gaps" }).boundingBox();
    const search = await page.getByRole("combobox", { name: /Search/ }).boundingBox();
    const nav = await page.getByRole("navigation", { name: "Main" }).boundingBox();
    for (const box of [search!, nav!]) expect(Math.abs(box.y + box.height / 2 - (title!.y + title!.height / 2))).toBeLessThan(8);
  });
}

test("the site title keeps its colour on hover", async ({ page }) => {
  await page.goto("#/");
  const title = page.getByRole("link", { name: "AI Language Gaps" });
  const before = await title.evaluate((el) => getComputedStyle(el).color);
  await title.hover();
  await expect.poll(() => title.evaluate((el) => getComputedStyle(el).color)).toBe(before);
});

test("the opening text spans the page width", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 900 });
  await page.goto("#/");
  const intro = await page.getByRole("region", { name: "Why this matters" }).locator("p").first().boundingBox();
  const filters = await page.getByRole("form", { name: "Filters" }).boundingBox();
  expect(intro!.width).toBeGreaterThan(filters!.width * 0.95);
});

test("the overview heading is announced but takes no space", async ({ page }) => {
  await page.goto("#/");
  const heading = page.getByRole("heading", { level: 1, name: "Where language data for AI is scarce" });
  await expect(heading).toHaveCount(1);
  expect((await heading.boundingBox())!.height).toBeLessThanOrEqual(1);
});

test("the region and country selection stays in view while scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 800 });
  await page.goto("#/");
  await page.getByRole("heading", { name: "Explore the data" }).scrollIntoViewIfNeeded();
  await expect(page.getByRole("form", { name: "Filters" })).toBeInViewport();
});
