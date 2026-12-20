import type { ColumnDef } from "@tanstack/react-table";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { DataTable } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { FilterBar } from "../components/FilterBar";
import { Figures } from "../components/Figures";
import { ScatterChart } from "../components/ScatterChart";
import { TierBadge } from "../components/TierBadge";
import { TierDistribution } from "../components/TierDistribution";
import { summarise } from "../data/aggregate";
import type { CsvColumn } from "../data/csv";
import { applyFilters, parseFilters, toParams, type Filters } from "../data/filters";
import { TIER_LABEL, formatCount, formatShare } from "../data/format";
import type { Bundle, Language } from "../data/types";

interface GeoRow {
  key: string;
  name: string;
  region: string;
  languages: number;
  lowShare: number | null;
  populationShare: number | null;
  censusYear: number | null;
  censusPartial: boolean;
}

type Tab = "countries" | "regions" | "languages";
const TABS: { id: Tab; label: string }[] = [
  { id: "countries", label: "Countries" },
  { id: "regions", label: "Regions" },
  { id: "languages", label: "Languages" },
];
const EMPTY = "No languages match these filters.";

function geoRows(bundle: Bundle, inView: Language[]) {
  const byCountry = new Map<string, Language[]>();
  for (const l of inView) for (const c of l.countries) byCountry.set(c, [...(byCountry.get(c) ?? []), l]);
  const countries: GeoRow[] = bundle.countries
    .filter((c) => byCountry.has(c.key))
    .map((c) => {
      const langs = byCountry.get(c.key)!;
      const pop = c.population;
      const usable = pop && (pop.status === "available" || pop.status === "partial");
      return { key: c.key, name: c.name, region: c.region_name, languages: langs.length,
        lowShare: summarise(langs).lowShare, populationShare: usable ? pop.share_low_or_very_low : null,
        censusYear: usable ? pop.census_year : null, censusPartial: Boolean(usable && pop.status === "partial") };
    });
  const regions: GeoRow[] = bundle.regions
    .map((r) => {
      const members = new Set(r.countries);
      // A language spoken in several countries of the region counts once.
      const langs = inView.filter((l) => l.countries.some((c) => members.has(c)));
      return { key: r.key, name: r.name, region: r.name, languages: langs.length, lowShare: summarise(langs).lowShare,
        populationShare: null, censusYear: null, censusPartial: false };
    })
    .filter((r) => r.languages > 0);
  return { countries, regions };
}

const countryColumns: ColumnDef<GeoRow, unknown>[] = [
  { accessorKey: "name", header: "Country", cell: (c) => <Link to={`/country/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "region", header: "Region" },
  { accessorKey: "languages", header: "Languages in view", cell: (c) => <span className="num">{c.row.original.languages}</span> },
  { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => <span className="num">{formatShare(c.row.original.lowShare)}</span> },
  {
    accessorKey: "populationShare", header: "Population affected", sortUndefined: "last",
    cell: ({ row: { original: r } }) => r.populationShare === null ? "—" : (
      <span className="num">{formatShare(r.populationShare)} <span className="small muted">(census {r.censusYear}{r.censusPartial ? ", partial coverage" : ""})</span></span>
    ),
  },
];
const regionColumns: ColumnDef<GeoRow, unknown>[] = [
  { accessorKey: "name", header: "Region", cell: (c) => <Link to={`/region/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "languages", header: "Languages in view", cell: (c) => <span className="num">{c.row.original.languages}</span> },
  { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => <span className="num">{formatShare(c.row.original.lowShare)}</span> },
];
const languageColumns: ColumnDef<Language, unknown>[] = [
  { accessorKey: "name", header: "Language", cell: (c) => <Link to={`/language/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "family", header: "Family" },
  { accessorKey: "tier", header: "Text-data level", cell: (c) => <TierBadge tier={c.row.original.tier} /> },
  { accessorKey: "words", header: "Words", sortUndefined: "last", cell: (c) => <span className="num">{formatCount(c.row.original.words)}</span> },
  { accessorKey: "speakers", header: "Speakers", sortUndefined: "last", cell: (c) => <span className="num">{formatCount(c.row.original.speakers)}</span> },
];
const geoCsv: CsvColumn<GeoRow>[] = [
  { key: "name", header: "Name" }, { key: "region", header: "Region" }, { key: "languages", header: "Languages in view" },
  { key: "lowShare", header: "Low-resource share" }, { key: "populationShare", header: "Population affected share" },
  { key: "censusYear", header: "Census year" }, { key: "censusPartial", header: "Census coverage below 80%" },
];
const languageCsv: CsvColumn<Language>[] = [
  { key: "name", header: "Language" }, { key: "iso", header: "ISO 639-3" }, { key: "key", header: "Glottocode" },
  { key: "family", header: "Family" }, { key: "tier", header: "Text-data level" }, { key: "words", header: "Words" },
  { key: "speakers", header: "Speakers (global estimate)" }, { key: "opus_pairs", header: "OPUS sentence pairs with English (raw)" },
];

export function Overview({ bundle }: { bundle: Bundle }) {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const filters = useMemo(() => parseFilters(new URLSearchParams(query)), [query]);
  const setFilters = (f: Filters) => setParams(toParams(f), { replace: true });
  const [tab, setTab] = useState<Tab>("countries");

  const inView = useMemo(() => applyFilters(bundle, filters), [bundle, filters]);
  const summary = summarise(inView);
  const { countries, regions } = useMemo(() => geoRows(bundle, inView), [bundle, inView]);
  const singleCountry = filters.country ? bundle.countries.find((c) => c.key === filters.country) : undefined;

  return (
    <>
      <section className="page-intro">
        <h1 tabIndex={-1}>Where language data for AI is scarce</h1>
        <p>
          Explore which languages have little digital text for building AI, who speaks them, and where related
          languages might share technical approaches. Figures integrate published research data; they are not a ranking.
        </p>
      </section>
      <FilterBar bundle={bundle} filters={filters} onChange={setFilters} />
      <Figures summary={summary} population={singleCountry?.population} />
      {inView.length === 0 ? (
        <section className="panel">
          <EmptyState title={EMPTY.replace(".", "")}>
            <button type="button" className="button" onClick={() => setFilters({})}>Clear filters</button>
          </EmptyState>
        </section>
      ) : (
        <div className="chart-row">
          <ScatterChart languages={inView} />
          <TierDistribution summary={summary} />
        </div>
      )}
      <section className="panel" aria-labelledby="tables-title">
        <div className="panel__head">
          <h2 id="tables-title">Explore the data</h2>
          <div role="tablist" aria-label="Table" className="tabs">
            {TABS.map((t) => (
              <button key={t.id} type="button" role="tab" id={`tab-${t.id}`} aria-selected={tab === t.id}
                aria-controls={`panel-${t.id}`} className="tab" onClick={() => setTab(t.id)}>{t.label}</button>
            ))}
          </div>
        </div>
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === "countries" && <DataTable label="Countries" rows={countries} columns={countryColumns} csvColumns={geoCsv}
            exportName="countries" initialSort={[{ id: "name", desc: false }]} empty={EMPTY} />}
          {tab === "regions" && <DataTable label="Regions" rows={regions} columns={regionColumns} csvColumns={geoCsv}
            exportName="regions" initialSort={[{ id: "name", desc: false }]} empty={EMPTY} />}
          {tab === "languages" && <DataTable label="Languages" rows={inView} columns={languageColumns} csvColumns={languageCsv}
            exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY} />}
        </div>
        <p className="small muted">
          Low-resource shares count languages with a measured text-data level ({Object.values(TIER_LABEL).slice(0, 4).join(", ").toLowerCase()}).
          Population shares are national census figures (people whose census language is low-resource, out of everyone
          with a stated language); they don’t change with the language filters.
        </p>
      </section>
    </>
  );
}
