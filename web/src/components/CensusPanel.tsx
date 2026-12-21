import { POPULATION_STATUS_TEXT, formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
import type { Population } from "../data/types";

const CENSUS_TITLE = "Population whose census language is low-resource";

export function CensusPanel({ population }: { population: Population | null }) {
  const usable = hasCensusShare(population);
  return (
    <section className="panel" aria-labelledby="census-title">
      <h2 id="census-title">{CENSUS_TITLE}</h2>
      {!population ? (
        <p className="muted">No usable census language table for this country in the UN Demographic Yearbook.</p>
      ) : (
        <>
          {usable && (
            <p className="census__share">
              {population.status === "partial" && "At least "}
              <span className="figure__value num" data-testid="census-share">{formatShare(population.share_low_or_very_low)}</span>{" "}
              of people with a stated language in the {population.census_year} census;{" "}
              {formatShare(population.coverage)} of people matched to a classified language. People recorded as “not
              stated” or with no language are left out of both percentages.
            </p>
          )}
          <p className={usable ? "small muted" : undefined}>
            {POPULATION_STATUS_TEXT[population.status]} Census year {population.census_year}.
          </p>
          {population.footnotes && (
            <p className="small muted"><strong>Population universe and notes:</strong> {population.footnotes}</p>
          )}
          <p className="small muted">
            Source: UN Demographic Yearbook, population by language. Language concepts vary by census (mother tongue,
            home language); unmatched labels lower coverage rather than being guessed.
          </p>
        </>
      )}
    </section>
  );
}
