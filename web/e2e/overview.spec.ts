import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

import { fixtureData, inRegion, living, pick } from "./helpers";


test("the flow splits languages by measurement, then level, then speaker estimates", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const measured = languages.filter((l) => l.words !== null && l.speakers !== null);
  const speakers = (ls: typeof languages) => ls.reduce((t, l) => t + (l.speakers ?? 0), 0);
  const extreme = measured.filter((l) => l.tier === "very_low");
  const pct = (part: number, whole: number) => `${Math.round((100 * part) / whole)}%`;
  await page.goto("#/");
  const table = page.getByRole("table", { name: "Languages by measurement and level" });
  const row = (name: string) => table.getByRole("row").filter({ has: page.getByRole("rowheader", { name, exact: true }) });
  await expect(row("Living languages")).toContainText(String(languages.length));
  await expect(row("Measured")).toContainText(`${measured.length} (${pct(measured.length, languages.length)})`);
  await expect(row("Not measured")).toContainText(String(languages.length - measured.length));
  await expect(row("Extreme-low")).toContainText(String(extreme.length));
  await expect(row("Extreme-low")).toContainText(pct(speakers(extreme), speakers(measured)));
});

test("the opening states the problem with its key numbers and points to related languages", async ({ page }) => {
  await page.goto("#/");
  const intro = page.getByRole("region", { name: "Why this matters" });
  await expect(intro).toContainText("20 languages");
  await expect(intro).toContainText("this creates a language barrier to AI");
  await expect(intro).toContainText("Chichewa dominates everyday communication");
  await expect(intro.locator("strong").first()).toBeVisible();
  await expect(intro).toContainText("related languages");
  await expect(intro.getByRole("link", { name: "languages" , exact: true })).toHaveCount(0);
  const example = intro.getByTestId("transfer-example").getByRole("link").first();
  await expect(example).toHaveAttribute("href", /#\/language\//);
  await example.click();
  await expect(page.getByRole("region", { name: "Related languages" })).toBeVisible();
  await page.goto("#/");
  const key = page.getByRole("list", { name: "Resource levels" });
  await expect(key.getByRole("listitem")).toHaveText([/^Extreme-low/, /^Low/, /^Mid/, /^High/]);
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

test("the chart is an exploration tool: a cue, labelled languages, web text across", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  const english = languages.find((l) => l.iso === "eng")!;
  await page.goto("#/");
  const chart = page.getByRole("region", { name: "Explore languages by web text and speakers" });
  await expect(chart).toContainText("click a dot to open the language’s page");
  const canvas = chart.locator('.chart__canvas[data-ready="true"]');
  await expect(canvas.locator(".annotation-text").filter({ hasText: english.name })).toHaveCount(1);
  await expect(canvas.locator(".xtitle")).toHaveText("Words of web text (log scale)");
});

test("a region filter updates figures, chart and table together and survives reload", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  const ssf = inRegion(languages, countries, "SSF");
  await page.goto("#/");
  await pick(page, "Region", "Sub-Saharan Africa");
  await expect(page).toHaveURL(/region=SSF/);
  await expect(living(page)).toContainText(String(ssf.length));
  await expect(page.getByTestId("chart-count")).toHaveText(`${ssf.filter((l) => l.plottable).length} of ${ssf.length} languages plotted`);
  await page.getByRole("tab", { name: "Languages" }).click();
  await expect(page.getByRole("table", { name: "Languages", exact: true }).getByRole("row")).toHaveCount(ssf.length + 1);
  await page.reload();
  await expect(living(page)).toContainText(String(ssf.length));
});

test("filters that match nothing show an empty state with a way back", async ({ page, request }) => {
  const { languages, countries } = await fixtureData(request);
  expect(inRegion(languages, countries, "ECS").filter((l) => l.countries.includes("KHM"))).toEqual([]);
  await page.goto("#/?region=ECS&country=KHM");
  await expect(page.getByText("No languages match these filters").first()).toBeVisible();
  await expect(page.getByText("NaN")).toHaveCount(0);
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  await expect(living(page)).toContainText(String(languages.length));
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
  await pick(page, "Region", "Sub-Saharan Africa");
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  const canvas = page.locator('.chart__canvas[data-ready="true"]');
  // Polled: right after Clear filters the canvas may be mid-redraw, with no handlers attached yet.
  await expect.poll(() => canvas.evaluate((el) =>
    (el as unknown as { _ev?: { listeners: (e: string) => unknown[] } })._ev?.listeners("plotly_click").length)).toBe(1);
});

test("population figures carry their census context", async ({ page }) => {
  await page.goto("#/?country=IND");
  const census = page.getByRole("region", { name: "Population whose census language is low-resource" });
  // The fixture matches almost none of India's census labels, so its share is withheld.
  await expect(census).toContainText("fewer than half of the people in this census could be matched");
  await expect(census.getByTestId("census-share")).toHaveCount(0);
  await page.goto("#/?region=EAS");
  await page.getByRole("tab", { name: "Countries" }).click();
  const cambodia = page.getByRole("table", { name: "Countries" }).getByRole("row").filter({ hasText: "Cambodia" });
  await expect(cambodia).toContainText("census 2019");
});

test("the table follows the selection: regions, then countries, then languages", async ({ page, request }) => {
  const { countries } = await fixtureData(request);
  await page.goto("#/");
  await expect(page.getByRole("heading", { name: "By region" })).toBeVisible();
  const tabs = page.getByRole("tablist", { name: "Table" }).getByRole("tab");
  await expect(tabs).toHaveText(["Regions", "Languages"]);
  await page.getByRole("table", { name: "Regions" }).getByRole("button", { name: "East Asia & Pacific" }).click();
  await expect(page).toHaveURL(/region=EAS/);
  // The story above changes with the selection, so the page returns to the top.
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await expect(page.getByRole("heading", { name: "Countries in East Asia & Pacific" })).toBeVisible();
  await expect(tabs).toHaveText(["Countries", "Languages"]);
  // Only the region's own countries, though its languages are spoken elsewhere too.
  const eas = new Set(countries.filter((c) => c.region_code === "EAS").map((c) => c.name));
  const names = await page.getByRole("table", { name: "Countries" }).locator("tbody").getByRole("button").allTextContents();
  expect(names.length).toBeGreaterThan(0);
  expect(names.filter((n) => !eas.has(n))).toEqual([]);
  await page.getByRole("table", { name: "Countries" }).getByRole("button", { name: "Cambodia" }).click();
  await expect(page).toHaveURL(/country=KHM/);
  await expect(page.getByRole("tablist", { name: "Table" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Languages in Cambodia" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Languages", exact: true })).toContainText("Central Khmer");
});

test("the overview filters by place only", async ({ page, request }) => {
  const { languages } = await fixtureData(request);
  await page.goto("#/?tier=low");
  const filters = page.getByRole("form", { name: "Filters" });
  await expect(filters.getByRole("combobox")).toHaveCount(2);
  await expect(living(page)).toContainText(String(languages.length));
  await pick(page, "Country", "Cambodia", "Camb");
  await expect(page).toHaveURL(/country=KHM/);
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByRole("combobox", { name: "Country", exact: true })).toHaveValue("");
});

test("the filter bar is the only filter for the tables", async ({ page }) => {
  await page.goto("#/languages");
  await expect(page.getByRole("searchbox")).toHaveCount(0);
});
