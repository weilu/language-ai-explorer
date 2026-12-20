import type { ReactNode } from "react";

import type { Summary } from "../data/aggregate";
import { POPULATION_STATUS_TEXT, formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
import type { Population } from "../data/types";

function Figure({ label, value, children }: { label: string; value: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="figure">
      <div className="figure__value num">{value}</div>
      <div className="figure__label">{label}</div>
      <p className="figure__note">{children}</p>
    </div>
  );
}

export function Figures({ summary, population }: { summary: Summary; population?: Population | null }) {
  const usable = hasCensusShare(population);
  return (
    <section className="figures" aria-label="Headline figures">
      <Figure label="Languages in view" value={summary.total.toLocaleString("en")}>
        Living languages in Glottolog for this selection.
      </Figure>
      <Figure label="Low-resource share" value={formatShare(summary.lowShare)}>
        Very low or low text data, of {summary.known.toLocaleString("en")} measured languages;{" "}
        {summary.unknown.toLocaleString("en")} with no measurement.
      </Figure>
      {usable ? (
        <Figure label="Population affected" value={formatShare(population.share_low_or_very_low)}>
          Share of people whose census language is low-resource (census {population.census_year}, {formatShare(population.coverage)} matched).
          {population.status === "partial" && ` ${POPULATION_STATUS_TEXT.partial}`}
          {population.footnotes && ` Census notes: ${population.footnotes}`}
        </Figure>
      ) : (
        <Figure label="Speakers of low-resource languages" value={formatShare(summary.speakerShare)}>
          Share of BYOL global speaker estimates that belong to very low or low languages, among measured languages
          {summary.speakersMissing > 0 && ` (${summary.speakersMissing.toLocaleString("en")} without an estimate are left out)`}.
          People who speak several languages count once for each, so this is not a share of people.
        </Figure>
      )}
    </section>
  );
}
