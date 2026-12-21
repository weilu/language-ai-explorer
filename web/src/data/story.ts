import { isMeasured } from "./aggregate";
import type { Language } from "./types";

const wellResourced = (l: Language) => l.tier === "medium" || l.tier === "high";

// Beyond this ratio a far larger language would make the contrast about size, not data.
const MAX_SPEAKER_RATIO = 3;

// The most-spoken language with almost no web text against the least-spoken
// well-resourced one of comparable size, to show that speakers don't predict data.
export function populationContrast(languages: Language[]): { scarce: Language; rich: Language } | null {
  const measured = languages.filter(isMeasured);
  const scarce = measured.filter((l) => l.tier === "very_low").sort((a, b) => b.speakers! - a.speakers!)[0];
  if (!scarce) return null;
  const rich = measured.filter((l) => wellResourced(l) && l.speakers! <= scarce.speakers! * MAX_SPEAKER_RATIO)
    .sort((a, b) => a.speakers! - b.speakers!)[0];
  return rich ? { scarce, rich } : null;
}

export interface Concentration { wellResourced: number; wellResourcedShare: number; veryLow: number; veryLowShare: number }

export function concentration(languages: Language[]): Concentration | null {
  const measured = languages.filter(isMeasured);
  const total = measured.reduce((t, l) => t + l.speakers!, 0);
  if (!total) return null;
  const rich = measured.filter(wellResourced);
  const veryLow = measured.filter((l) => l.tier === "very_low");
  const share = (ls: Language[]) => ls.reduce((t, l) => t + l.speakers!, 0) / total;
  return { wellResourced: rich.length, wellResourcedShare: share(rich), veryLow: veryLow.length, veryLowShare: share(veryLow) };
}
