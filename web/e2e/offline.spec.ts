import { expect, test } from "@playwright/test";

test("deep link at a subpath survives reload and never leaves the origin", async ({ page, baseURL }) => {
  const origin = new URL(baseURL!).origin;
  const foreign: string[] = [];
  page.on("request", (request) => {
    if (!request.url().startsWith(origin)) foreign.push(request.url());
  });

  await page.goto("#/language/cent1989");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Central Khmer");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Central Khmer");
  await expect(page.getByRole("note")).toContainText("Test data — not for publication");
  expect(foreign).toEqual([]);
});
