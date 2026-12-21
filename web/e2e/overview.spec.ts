import { readFileSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

import { fixtureData, inRegion, pick } from "./helpers";

const figure = (page: Page, name: string) => page.getByRole("group", { name });

test("the funnel narrows from all languages to those with almost no web text", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const measured = languages.filter((l) => l.plottable);
  const speakers = (ls: typeof languages) => ls.reduce((t, l) => t + (l.speakers ?? 0), 0);
  const low = measured.filter((l) => l.tier === "very_low" || l.tier === "low");
  const veryLow = measured.filter((l) => l.tier === "very_low");
  const pct = (part: number, whole: number) => `${Math.round((100 * part) / whole)}%`;
  await page.goto("#/");
  await expect(figure(page, "Living languages")).toContainText(String(languages.length));
  await expect(figure(page, "Measured")).toContainText(String(measured.length));
  await expect(figure(page, "Measured")).toContainText(pct(measured.length, languages.length));
  await expect(figure(page, "Low-resource")).toContainText(String(low.length));
  await expect(figure(page, "Low-resource")).toContainText(`${pct(speakers(low), speakers(measured))} of speaker estimates`);
  await expect(figure(page, "Almost no web text")).toContainText(String(veryLow.length));
  await expect(figure(page, "Almost no web text")).toContainText(`${pct(speakers(veryLow), speakers(measured))} of speaker estimates`);
});

test("the opening example follows the selection", async ({ page }) => {
  await page.goto("#/");
  const intro = page.getByRole("region", { name: "Why this matters" });
  await expect(intro).toContainText("Zamir et al., 2026");
  await expect(intro).toContainText("Malawi");
  await page.goto("#/?country=KHM");
  await expect(intro).toContainText("In Cambodia");
  await expect(intro).not.toContainText("Malawi");
  await page.goto("#/?region=ECS");
  await expect(intro).not.toContainText("Malawi");
});

test("the chart's caption contrasts speakers with web text", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const measured = languages.filter((l) => l.plottable);
  const scarce = measured.filter((l) => l.tier === "very_low").sort((a, b) => b.speakers! - a.speakers!)[0]!;
  const rich = measured.filter((l) => (l.tier === "medium" || l.tier === "high") && l.speakers! <= scarce.speakers! * 3)
    .sort((a, b) => a.speakers! - b.speakers!)[0]!;
  await page.goto("#/");
  const story = page.getByRole("region", { name: "Speakers don’t guarantee data" });
  await expect(story).toContainText(scarce.name);
  await expect(story).toContainText(rich.name);
});

test("a region filter updates figures, chart and table together and survives reload", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  const ssf = inRegion(languages, countries, "SSF");
  await page.goto("#/");
  await pick(page, "Region", "Sub-Saharan Africa");
  await expect(page).toHaveURL(/region=SSF/);
  await expect(figure(page, "Living languages")).toContainText(String(ssf.length));
  await expect(page.getByTestId("chart-count")).toHaveText(`${ssf.filter((l) => l.plottable).length} of ${ssf.length} languages plotted`);
  await page.getByRole("tab", { name: "Languages" }).click();
  await expect(page.getByRole("table", { name: "Languages", exact: true }).getByRole("row")).toHaveCount(ssf.length + 1);
  await page.reload();
  await expect(figure(page, "Living languages")).toContainText(String(ssf.length));
});

test("filters that match nothing show an empty state with a way back", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  expect(inRegion(languages, countries, "ECS").filter((l) => l.tier === "very_low")).toEqual([]);
  await page.goto("#/?region=ECS&tier=very_low");
  await expect(page.getByText("No languages match these filters").first()).toBeVisible();
  await expect(page.getByText("NaN")).toHaveCount(0);
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  await expect(figure(page, "Living languages")).toContainText(String(languages.length));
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

interface PlotlyAxis { l2p: (v: number) => number; _offset: number }
interface PlotlyDiv extends HTMLElement {
  data: { x: number[]; y: number[]; customdata: string[] }[];
  _fullLayout: { xaxis: PlotlyAxis; yaxis: PlotlyAxis };
}

test("clicking a point on the chart opens that language", async ({ page }) => {
  await page.goto("#/");
  const canvas = page.locator('.chart__canvas[data-ready="true"]');
  await canvas.scrollIntoViewIfNeeded();
  // Ask Plotly where the point is (log axes take log10 values) rather than
  // scanning hover labels, which overlapping points make unreliable.
  const point = await canvas.evaluate((el, key) => {
    const gd = el as PlotlyDiv;
    for (const trace of gd.data) {
      const i = trace.customdata.indexOf(key);
      if (i < 0) continue;
      const { xaxis, yaxis } = gd._fullLayout;
      const box = gd.getBoundingClientRect();
      return {
        x: box.left + xaxis._offset + xaxis.l2p(Math.log10(trace.x[i]!)),
        y: box.top + yaxis._offset + yaxis.l2p(Math.log10(trace.y[i]!)),
      };
    }
    return null;
  }, "viet1252");
  expect(point).not.toBeNull();
  await page.mouse.move(point!.x, point!.y, { steps: 4 });
  await expect(page.locator(".hovertext").filter({ hasText: "Vietnamese" })).toBeAttached();
  await page.mouse.click(point!.x, point!.y);
  await expect(page).toHaveURL(/#\/language\/viet1252$/);
});

test("the chart has a table alternative", async ({ page }) => {
  await page.goto("#/");
  await page.getByRole("button", { name: "View as table" }).click();
  await expect(page.getByRole("table", { name: "Chart data" })).toContainText("Vietnamese");
});

test("CSV follows the table's sort order", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const last = [...languages].sort((a, b) => b.name.localeCompare(a.name))[0]!;
  await page.goto("#/");
  await page.getByRole("tab", { name: "Languages" }).click();
  // Sorted ascending by default; one click on the header sorts descending.
  await page.getByRole("button", { name: "Language", exact: true }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download CSV" }).click(),
  ]);
  const lines = readFileSync((await download.path())!, "utf8").trim().split(/\r\n/);
  expect(lines[1]!.startsWith(last.name)).toBe(true);
});

test("re-rendering the chart keeps a single click handler", async ({ page }) => {
  await page.goto("#/");
  await pick(page, "Resource level", "Low");
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  const canvas = page.locator('.chart__canvas[data-ready="true"]');
  // Polled: right after Clear filters the canvas may be mid-redraw, with no handlers attached yet.
  await expect.poll(() => canvas.evaluate((el) =>
    (el as unknown as { _ev?: { listeners: (e: string) => unknown[] } })._ev?.listeners("plotly_click").length)).toBe(1);
});

test("population figures carry their census context", async ({ page }) => {
  await page.goto("#/country/IND");
  await expect(page.getByRole("region", { name: "Population whose census language is low-resource" })).toContainText("Shown with caution");
  await page.goto("#/");
  await page.getByRole("tab", { name: "Countries" }).click();
  const cambodia = page.getByRole("table", { name: "Countries" }).getByRole("row").filter({ hasText: "Cambodia" });
  await expect(cambodia).toContainText("census 2019");
  await expect(page.getByText("don’t change with the language filters")).toBeVisible();
});

test("the data tables open on regions, then countries, then languages", async ({ page }) => {
  await page.goto("#/");
  const tabs = page.getByRole("tablist", { name: "Table" }).getByRole("tab");
  await expect(tabs).toHaveText(["Regions", "Countries", "Languages"]);
  await expect(page.getByRole("tab", { name: "Regions" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("table", { name: "Regions" })).toBeVisible();
});

test("country and family filters find options by typing", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  await page.goto("#/");
  await pick(page, "Country", "Cambodia", "Camb");
  await expect(page).toHaveURL(/country=KHM/);
  const family = languages.find((l) => l.countries.includes("KHM"))!.family;
  await pick(page, "Language family", family, family.slice(0, 4));
  await expect.poll(() => new URLSearchParams(page.url().split("?")[1]).get("family")).toBe(family);
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByRole("combobox", { name: "Country", exact: true })).toHaveValue("");
  await expect(figure(page, "Living languages")).toContainText(String(languages.length));
});

test("the filter bar is the only filter for the tables", async ({ page }) => {
  await page.goto("#/languages");
  await expect(page.getByRole("searchbox")).toHaveCount(0);
});

test("languages and speaker estimates are compared by resource level", async ({ page }) => {
  await page.goto("#/");
  const panel = page.getByRole("region", { name: "Most languages, few speakers" });
  await expect(panel.getByRole("table", { name: "Languages and speaker estimates by resource level" })).toContainText("Very low");
  await expect(panel).toContainText("of speaker estimates");
});
