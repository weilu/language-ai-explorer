import { expect, test } from "@playwright/test";

import type { Source } from "../src/data/types";

test("methodology lists every source with its licence and citation", async ({ page, request }) => {
  const sources: Source[] = await request.get("data/sources.json").then((r) => r.json());
  await page.goto("#/methodology");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Methodology and sources");
  const table = page.getByRole("table", { name: "Sources" });
  for (const source of sources) {
    const row = table.getByRole("row").filter({ hasText: source.name });
    await expect(row).toContainText(source.license);
  }
  await expect(table.getByRole("row").filter({ hasText: "EQUATE" })).toContainText("arXiv:2602.12018");
  await expect(page.getByText("5 million words", { exact: false }).first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Full attribution notice" })).toHaveAttribute("href", "./NOTICE.md");
});

test("each data-quality issue says what it means", async ({ page }) => {
  await page.goto("#/methodology");
  const table = page.getByRole("table", { name: "Data-quality issues" });
  await expect(table.getByRole("columnheader")).toHaveText(["Source", "Issue", "Count"]);
  const macro = table.getByRole("row").filter({ hasText: "opus" }).filter({ hasText: "macrolanguage" });
  await expect(macro).toContainText("covers several languages");
});
