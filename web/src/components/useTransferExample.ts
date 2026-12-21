import { useEffect, useMemo, useState } from "react";

import { getJson } from "../data/load";
import { pickTransferExample, transferCandidates } from "../data/story";
import type { Bundle, Language, LanguageDetail } from "../data/types";

type Example = ReturnType<typeof pickTransferExample>;

export function useTransferExample(bundle: Bundle, languages: Language[]): Example {
  const candidates = useMemo(() => transferCandidates(languages), [languages]);
  const tiers = useMemo(() => Object.fromEntries(bundle.languages.map((l) => [l.key, l.tier])), [bundle]);
  // Tagged with the candidates it was computed for, so a stale answer is never shown.
  const [result, setResult] = useState<{ for: Language[]; example: Example } | null>(null);
  useEffect(() => {
    let active = true;
    // A language whose detail fails to load simply isn't used as the example.
    Promise.all(candidates.map((l) => getJson<LanguageDetail>(`lang/${l.key}.json`).then((d) => d.relatives, () => [])))
      .then((lists) => {
        if (!active) return;
        const relatives = Object.fromEntries(candidates.map((l, i) => [l.key, lists[i]!]));
        setResult({ for: candidates, example: pickTransferExample(candidates, relatives, tiers) });
      });
    return () => {
      active = false;
    };
  }, [candidates, tiers]);
  return result?.for === candidates ? result.example : null;
}
