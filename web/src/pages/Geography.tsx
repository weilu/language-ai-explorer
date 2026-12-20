import { Link, useParams } from "react-router";

import { DataTable } from "../components/DataTable";
import { Figures } from "../components/Figures";
import { ScatterChart } from "../components/ScatterChart";
import { TierDistribution } from "../components/TierDistribution";
import { EMPTY_FILTERS, languageCsv, languageColumns } from "../components/columns";
import { summarise } from "../data/aggregate";
import { POPULATION_STATUS_TEXT, formatShare } from "../data/format";
import type { Bundle, Language, Population } from "../data/types";
import { NotFound } from "./NotFound";

const CENSUS_TITLE = "Population whose census language is low-resource";

function CensusPanel({ population }: { population: Population | null }) {
  const usable = population && (population.status === "available" || population.status === "partial");
  return (
    <section className="panel" aria-labelledby="census-title">
      <h2 id="census-title">{CENSUS_TITLE}</h2>
      {!population ? (
        <p className="muted">No usable census language table for this country in the UN Demographic Yearbook.</p>
      ) : (
        <>
          {usable && (
            <p className="census__share">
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

function GeographyPage({ title, subtitle, languages, population }: {
  title: string; subtitle: string; languages: Language[]; population?: Population | null;
}) {
  const summary = summarise(languages);
  return (
    <>
      <nav aria-label="Breadcrumb" className="small"><Link to="/countries">Countries and regions</Link></nav>
      <section className="page-intro">
        <h1 tabIndex={-1}>{title}</h1>
        <p>{subtitle}</p>
      </section>
      <Figures summary={summary} population={population} />
      {population !== undefined && <CensusPanel population={population} />}
      <p className="muted">
        {summary.unknown.toLocaleString("en")} of {summary.total.toLocaleString("en")} associated languages have no
        text-data measurement, so they can’t be placed on the chart.
      </p>
      {languages.length > 0 && (
        <div className="chart-row">
          <ScatterChart languages={languages} />
          <TierDistribution summary={summary} />
        </div>
      )}
      <section className="panel" aria-labelledby="langs-title">
        <h2 id="langs-title">Languages</h2>
        <DataTable label="Languages" rows={languages} columns={languageColumns} csvColumns={languageCsv}
          exportName={title.toLowerCase().replace(/\W+/g, "-")} initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
      </section>
    </>
  );
}

export function CountryPage({ bundle }: { bundle: Bundle }) {
  const { iso3 } = useParams();
  const country = bundle.countries.find((c) => c.key === iso3);
  if (!country) return <NotFound what="Country" />;
  return (
    <GeographyPage title={country.name} subtitle={`${country.region_name}. Languages Glottolog associates with this country.`}
      languages={bundle.languages.filter((l) => l.countries.includes(country.key))} population={country.population} />
  );
}

export function RegionPage({ bundle }: { bundle: Bundle }) {
  const { code } = useParams();
  const region = bundle.regions.find((r) => r.key === code);
  if (!region) return <NotFound what="Region" />;
  const members = new Set(region.countries);
  return (
    <GeographyPage title={region.name} subtitle={`World Bank region, ${region.countries.length} countries. Each language counts once.`}
      languages={bundle.languages.filter((l) => l.countries.some((c) => members.has(c)))} />
  );
}
