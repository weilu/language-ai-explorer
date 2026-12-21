import { sharesWrittenStandard } from "./story";
import type { Language, Tier } from "./types";

const PADDING = 0.5;

// Log-axis range (in log10 units) that keeps every plotted value visible.
export function logRange(values: number[]): [number, number] {
  const positive = values.filter((v) => v > 0);
  if (positive.length === 0) return [3, 13];
  return [Math.log10(Math.min(...positive)) - PADDING, Math.log10(Math.max(...positive)) + PADDING];
}

const PER_LEVEL = 3;
const LEVELS: Tier[] = ["very_low", "low", "medium", "high"];
// Below this, a handful of speakers turns words-per-speaker into noise.
const MIN_DENSE_SPEAKERS = 1e5;
// Labels closer than this, in decades on each log axis, overlap at the chart's size.
const GAP_WORDS = 0.6;
const GAP_SPEAKERS = 0.35;

// Keys to label on the chart, as BYOL's Figure 3 does: the most-spoken languages
// of each level, plus the one with most web text per speaker (BYOL's Icelandic
// case), skipping any that would overlap a label already placed. Languages whose
// speakers share a better-resourced standard are skipped, as in the opening example;
// `all` is the whole bundle, since that standard may lie outside the view.
export function notableLanguages(languages: Language[], all: Map<string, Language>): string[] {
  const shares = sharesWrittenStandard(all);
  // Only positive values can sit on the log axes.
  const measured = languages.filter((l) => l.plottable && !shares(l));
  const dense = measured.filter((l) => l.speakers! >= MIN_DENSE_SPEAKERS)
    .sort((a, b) => b.words! / b.speakers! - a.words! / a.speakers!)[0];
  const priority = [
    ...LEVELS.flatMap((tier) => measured.filter((l) => l.tier === tier)
      .sort((a, b) => b.speakers! - a.speakers!).slice(0, PER_LEVEL)),
    ...(dense ? [dense] : []),
  ];
  const near = (a: Language, b: Language) =>
    Math.abs(Math.log10(a.words! / b.words!)) < GAP_WORDS && Math.abs(Math.log10(a.speakers! / b.speakers!)) < GAP_SPEAKERS;
  const placed: Language[] = [];
  for (const l of priority) if (!placed.some((p) => p.key === l.key || near(p, l))) placed.push(l);
  return placed.map((l) => l.key);
}
