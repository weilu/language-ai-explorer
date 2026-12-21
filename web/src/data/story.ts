import { isMeasured } from "./aggregate";
import type { Language, LanguageDetail, Tier } from "./types";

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

// Whether a language's speakers usually share a better-resourced written standard:
// its macrolanguage has a better-resourced member (Wu in Chinese, Algerian in
// Arabic), or it is a known vernacular. Built once per bundle of languages.
export function sharesWrittenStandard(languages: Map<string, Language>): (l: Language) => boolean {
  const best = new Map<string, number>();
  for (const l of languages.values()) {
    if (l.macrolanguage) best.set(l.macrolanguage, Math.max(best.get(l.macrolanguage) ?? -1, RANK[l.tier]));
  }
  return (l) => Boolean(l.iso && DIGLOSSIA[l.iso])
    || Boolean(l.macrolanguage && (best.get(l.macrolanguage) ?? -1) > RANK[l.tier]);
}

// Prefers a candidate with a better-resourced relative; otherwise any candidate whose page has relatives.
export function pickTransferExample(
  candidates: Language[], relatives: Record<string, Relative[]>, languages: Map<string, Language>,
): { language: Language; relative: (Relative & { tier: Tier }) | null } | null {
  const rank = (key: string) => RANK[languages.get(key)?.tier ?? "unknown"];
  const shares = sharesWrittenStandard(languages);
  const pool = candidates.filter((l) => !shares(l));
  // A close high-resource relative spoken wherever the candidate is spoken is, in
  // practice, a national language its speakers already use (Picard and French).
  const coTerritorial = (l: Language, r: Relative) => {
    const other = languages.get(r.key);
    return other?.tier === "high" && l.countries.every((c) => other.countries.includes(c));
  };
  const usable = pool.filter((l) => !(relatives[l.key] ?? []).some((r) => coTerritorial(l, r)));
  for (const language of usable) {
    const rels = relatives[language.key] ?? [];
    const better = rels.filter((r) => rank(r.key) > RANK[language.tier])
      .sort((a, b) => rank(b.key) - rank(a.key))[0];
    if (better) return { language, relative: { ...better, tier: languages.get(better.key)!.tier } };
  }
  const withRelatives = usable.find((l) => (relatives[l.key] ?? []).length > 0);
  return withRelatives ? { language: withRelatives, relative: null } : null;
}
