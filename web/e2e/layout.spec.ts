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
