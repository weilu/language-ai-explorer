import { isMeasured } from "./aggregate";
import type { Language, LanguageDetail, Tier } from "./types";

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

type Relative = LanguageDetail["relatives"][number];
const RANK: Record<Tier, number> = { unknown: -1, very_low: 0, low: 1, medium: 2, high: 3 };
// Enough to usually find a relative with more data; each detail file is about 4 KB.
const MAX_CANDIDATES = 12;

// The most-spoken low and extreme-low languages: the ones transfer matters for.
export function transferCandidates(languages: Language[]): Language[] {
  return languages.filter((l) => isMeasured(l) && (l.tier === "very_low" || l.tier === "low"))
    .sort((a, b) => b.speakers! - a.speakers!).slice(0, MAX_CANDIDATES);
}

// Prefers a candidate with a better-resourced relative, which illustrates
// transfer; otherwise any candidate whose page has relatives to show.
export function pickTransferExample(
  candidates: Language[], relatives: Record<string, Relative[]>, tiers: Record<string, Tier>,
): { language: Language; relative: (Relative & { tier: Tier }) | null } | null {
  const rank = (key: string) => RANK[tiers[key] ?? "unknown"];
  for (const language of candidates) {
    const better = (relatives[language.key] ?? []).filter((r) => rank(r.key) > RANK[language.tier])
      .sort((a, b) => rank(b.key) - rank(a.key))[0];
    if (better) return { language, relative: { ...better, tier: tiers[better.key]! } };
  }
  const withRelatives = candidates.find((l) => (relatives[l.key] ?? []).length > 0);
  return withRelatives ? { language: withRelatives, relative: null } : null;
}
