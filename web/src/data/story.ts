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
// Deep enough to usually find a clean example; detail files (about 4 KB each)
// are fetched in batches, stopping at the first hit.
const MAX_CANDIDATES = 30;

// The most-spoken low and extreme-low languages: the ones transfer matters for.
export function transferCandidates(languages: Language[]): Language[] {
  return languages.filter((l) => isMeasured(l) && (l.tier === "very_low" || l.tier === "low"))
    .sort((a, b) => b.speakers! - a.speakers!).slice(0, MAX_CANDIDATES);
}

// Vernaculars and regional languages whose speakers almost all read and write a
// standard language, outside any ISO macrolanguage; like Wu with Mandarin, they
// illustrate diglossia, not a barrier. Hand-kept: extend as cases turn up.
const DIGLOSSIA: Record<string, string> = {
  gsw: "deu", bar: "deu", swg: "deu", nds: "deu", // Alemannic, Bavarian, Swabian, Low German: Standard German
  nap: "ita", scn: "ita", vec: "ita", lmo: "ita", pms: "ita", lij: "ita", // Italo-Romance varieties: Italian
  vls: "nld", zea: "nld", lim: "nld", // West Flemish, Zeelandic, Limburgish: Dutch
  oci: "fra", frp: "fra", bre: "fra", // Occitan, Arpitan, Breton: French
  syl: "ben", // Sylheti: Standard Bengali
  tts: "tha", // Northeastern (Isan) Thai: Standard Thai
};

// A language whose macrolanguage has a better-resourced member (Wu in Chinese,
// Algerian in Arabic) or that is a known vernacular usually shares that written standard.
function eligible(candidates: Language[], languages: Map<string, Language>): Language[] {
  const best = new Map<string, number>();
  for (const l of languages.values()) {
    if (l.macrolanguage) best.set(l.macrolanguage, Math.max(best.get(l.macrolanguage) ?? -1, RANK[l.tier]));
  }
  return candidates.filter((l) => !(l.iso && DIGLOSSIA[l.iso])
    && !(l.macrolanguage && (best.get(l.macrolanguage) ?? -1) > RANK[l.tier]));
}

// Prefers a candidate with a better-resourced relative; otherwise any candidate whose page has relatives.
export function pickTransferExample(
  candidates: Language[], relatives: Record<string, Relative[]>, languages: Map<string, Language>,
): { language: Language; relative: (Relative & { tier: Tier }) | null } | null {
  const rank = (key: string) => RANK[languages.get(key)?.tier ?? "unknown"];
  const pool = eligible(candidates, languages);
  // A close high-resource relative spoken wherever the candidate is spoken is, in
  // practice, a national language its speakers already use (Picard and French).
  const coTerritorial = (l: Language, r: Relative) => {
    const other = languages.get(r.key);
    return other?.tier === "high" && l.countries.every((c) => other.countries.includes(c));
  };
  for (const language of pool) {
    const rels = relatives[language.key] ?? [];
    if (rels.some((r) => coTerritorial(language, r))) continue;
    const better = rels.filter((r) => rank(r.key) > RANK[language.tier])
      .sort((a, b) => rank(b.key) - rank(a.key))[0];
    if (better) return { language, relative: { ...better, tier: languages.get(better.key)!.tier } };
  }
  const withRelatives = pool.find((l) => (relatives[l.key] ?? []).length > 0);
  return withRelatives ? { language: withRelatives, relative: null } : null;
}
