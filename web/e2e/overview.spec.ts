import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import { fixtureData, inRegion } from "./helpers";

const figure = (page: Page, name: string) => page.getByRole("group", { name });

test("headline figures state their denominators", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const unknown = languages.filter((l) => l.tier === "unknown").length;
  await page.goto("#/");
  await expect(figure(page, "Languages in view")).toContainText(String(languages.length));
  const share = figure(page, "Low-resource share");
  await expect(share).toContainText(`of ${languages.length - unknown} measured languages`);
  await expect(share).toContainText(`${unknown} with no measurement`);
  await expect(figure(page, "Population affected")).toContainText("country pages");
});

test("a region filter updates figures, chart and table together and survives reload", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  const ssf = inRegion(languages, countries, "SSF");
  await page.goto("#/");
  await page.getByLabel("Region", { exact: true }).selectOption("SSF");
  await expect(page).toHaveURL(/region=SSF/);
  await expect(figure(page, "Languages in view")).toContainText(String(ssf.length));
  await expect(page.getByTestId("chart-count")).toHaveText(`${ssf.filter((l) => l.plottable).length} plotted`);
  await page.getByRole("tab", { name: "Languages" }).click();
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(ssf.length + 1);
  await page.reload();
  await expect(figure(page, "Languages in view")).toContainText(String(ssf.length));
});

test("the share for one country matches the pipeline's own aggregate", async ({ page, request }) => {
  const { countries } = await fixtureData(request);
  const khm = countries.find((c) => c.key === "KHM")!;
  await page.goto("#/?country=KHM");
  await expect(figure(page, "Low-resource share")).toContainText(`${Math.round(khm.low_share! * 100)}%`);
});

test("filters that match nothing show an empty state with a way back", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  expect(inRegion(languages, countries, "ECS").filter((l) => l.tier === "very_low")).toEqual([]);
  await page.goto("#/?region=ECS&tier=very_low");
  await expect(figure(page, "Languages in view")).toContainText("0");
  await expect(page.getByText("No languages match these filters").first()).toBeVisible();
  await expect(page.getByText("NaN")).toHaveCount(0);
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  await expect(figure(page, "Languages in view")).toContainText(String(languages.length));
});

test("languages that can't be plotted are listed with the reason", async ({ page }) => {
  await page.goto("#/");
  const notPlotted = page.getByTestId("not-plotted");
  await notPlotted.getByText(/not plotted/).click();
  await expect(notPlotted).toContainText("Hausa");
  await expect(notPlotted).toContainText("no speaker estimate");
});

test("CSV download contains the rows in view", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  const ssf = inRegion(languages, countries, "SSF");
  await page.goto("#/?region=SSF");
  await page.getByRole("tab", { name: "Languages" }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download CSV" }).click(),
  ]);
  const lines = readFileSync((await download.path())!, "utf8").trim().split(/\r\n/);
  expect(lines[0]).toContain("Language");
  expect(lines).toHaveLength(ssf.length + 1);
});

test("clicking a point on the chart opens that language", async ({ page }) => {
  await page.goto("#/");
  const points = page.locator(".scatterlayer .point");
  await expect(points.first()).toBeAttached();
  const count = await points.count();
  await page.locator(".chart__canvas").scrollIntoViewIfNeeded();
  // Plotly detects hover and clicks on its drag layer above the points, so drive the real mouse.
  for (let i = 0; i < count; i += 1) {
    const box = (await points.nth(i).boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 4 });
    if (await page.locator(".hovertext").filter({ hasText: "Vietnamese" }).count()) {
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
      await expect(page).toHaveURL(/#\/language\/viet1252$/);
      return;
    }
  }
  throw new Error("Vietnamese point not found");
});

test("the chart has a table alternative", async ({ page }) => {
  await page.goto("#/");
  await page.getByRole("button", { name: "View as table" }).click();
  await expect(page.getByRole("table", { name: "Chart data" })).toContainText("Vietnamese");
});
