import { isMeasured } from "./aggregate";
import type { Language } from "./types";

const wellResourced = (l: Language) => l.tier === "medium" || l.tier === "high";

// Beyond this ratio a far larger language would make the contrast about size, not data.
const MAX_SPEAKER_RATIO = 3;

// The most-spoken extreme-low-resource language against the least-spoken
// well-resourced one of comparable size, to show that speakers don't predict data.
export function populationContrast(languages: Language[]): { scarce: Language; rich: Language } | null {
  const measured = languages.filter(isMeasured);
  const scarce = measured.filter((l) => l.tier === "very_low").sort((a, b) => b.speakers! - a.speakers!)[0];
  if (!scarce) return null;
  const rich = measured.filter((l) => wellResourced(l) && l.speakers! <= scarce.speakers! * MAX_SPEAKER_RATIO)
    .sort((a, b) => a.speakers! - b.speakers!)[0];
  return rich ? { scarce, rich } : null;
}
