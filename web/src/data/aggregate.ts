import { TIERS } from "./format";
import type { Language, Tier } from "./types";

export interface Summary {
  total: number;
  known: number;
  lowOrVeryLow: number;
  unknown: number;
  lowShare: number | null;
  speakerShare: number | null;
  speakersMissing: number;
  tierCounts: Record<Tier, number>;
}

// Same rule as pipeline aggregate._summarise: the share's denominator is
// languages with a measured tier, so "no measurement" never counts as low.
export function summarise(languages: Language[]): Summary {
  const tierCounts = Object.fromEntries(TIERS.map((t) => [t, 0])) as Record<Tier, number>;
  for (const language of languages) tierCounts[language.tier] += 1;
  const unknown = tierCounts.unknown;
  const known = languages.length - unknown;
  const lowOrVeryLow = tierCounts.very_low + tierCounts.low;
  // BYOL estimates are global and count multilingual people once per language,
  // so this weights languages by speakers; it is not a share of people.
  let speakers = 0, lowSpeakers = 0, speakersMissing = 0;
  for (const language of languages) {
    if (language.tier === "unknown") continue;
    if (language.speakers === null) { speakersMissing += 1; continue; }
    speakers += language.speakers;
    if (language.tier === "very_low" || language.tier === "low") lowSpeakers += language.speakers;
  }
  return {
    total: languages.length, known, lowOrVeryLow, unknown, lowShare: known ? lowOrVeryLow / known : null,
    speakerShare: speakers ? lowSpeakers / speakers : null, speakersMissing, tierCounts,
  };
}
