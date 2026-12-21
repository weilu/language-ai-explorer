import { useEffect, useMemo, useState } from "react";

import { getJson } from "../data/load";
import { pickTransferExample, transferCandidates } from "../data/story";
import type { Bundle, Language, LanguageDetail } from "../data/types";

type Example = ReturnType<typeof pickTransferExample>;
type Relatives = LanguageDetail["relatives"];

const BATCH = 6;

export function useTransferExample(bundle: Bundle, languages: Language[]): Example {
  const candidates = useMemo(() => transferCandidates(languages), [languages]);
  const byKey = useMemo(() => new Map(bundle.languages.map((l) => [l.key, l])), [bundle]);
  // Tagged with the candidates it was computed for, so a stale answer is never shown.
  const [result, setResult] = useState<{ for: Language[]; example: Example } | null>(null);
  useEffect(() => {
    let active = true;
    (async () => {
      const relatives: Record<string, Relatives> = {};
      let example: Example = null;
      for (let i = 0; i < candidates.length && active; i += BATCH) {
        const batch = candidates.slice(i, i + BATCH);
        // A language whose detail fails to load simply isn't used as the example.
        const lists = await Promise.all(batch.map((l) =>
          getJson<LanguageDetail>(`lang/${l.key}.json`).then((d) => d.relatives, (): Relatives => [])));
        batch.forEach((l, j) => { relatives[l.key] = lists[j]!; });
        example = pickTransferExample(candidates.slice(0, i + BATCH), relatives, byKey);
        if (example?.relative) break;
      }
      if (active) setResult({ for: candidates, example });
    })();
    return () => {
      active = false;
    };
  }, [candidates, byKey]);
  return result?.for === candidates ? result.example : null;
}
