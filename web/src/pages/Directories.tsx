import type { ColumnDef } from "@tanstack/react-table";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";

import { DataTable } from "../components/DataTable";
import { FilterBar } from "../components/FilterBar";
import { EMPTY_FILTERS, languageCsv, languageColumns } from "../components/columns";
import type { CsvColumn } from "../data/csv";
import { applyFilters, parseFilters, toParams } from "../data/filters";
import { formatShare } from "../data/format";
import type { Bundle, Country, Region } from "../data/types";

const countryColumns: ColumnDef<Country, unknown>[] = [
  { accessorKey: "name", header: "Country", cell: (c) => <Link to={`/country/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "region_name", header: "Region" },
  { accessorKey: "languages_total", header: "Languages", cell: (c) => <span className="num">{c.row.original.languages_total}</span> },
  { accessorKey: "low_share", header: "Low-resource share", sortUndefined: "last", cell: (c) => <span className="num">{formatShare(c.row.original.low_share)}</span> },
];
const countryCsv: CsvColumn<Country>[] = [
  { key: "name", header: "Country" }, { key: "key", header: "ISO3" }, { key: "region_name", header: "Region" },
  { key: "languages_total", header: "Languages" }, { key: "low_share", header: "Low-resource share" },
];
const regionColumns: ColumnDef<Region, unknown>[] = [
  { accessorKey: "name", header: "Region", cell: (c) => <Link to={`/region/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "languages_total", header: "Languages", cell: (c) => <span className="num">{c.row.original.languages_total}</span> },
  { accessorKey: "low_share", header: "Low-resource share", sortUndefined: "last", cell: (c) => <span className="num">{formatShare(c.row.original.low_share)}</span> },
];
const regionCsv: CsvColumn<Region>[] = [
  { key: "name", header: "Region" }, { key: "languages_total", header: "Languages" }, { key: "low_share", header: "Low-resource share" },
];

export function CountriesDirectory({ bundle }: { bundle: Bundle }) {
  return (
    <>
      <section className="page-intro">
        <h1 tabIndex={-1}>Countries and regions</h1>
        <p>Language resource gaps by country and World Bank region. Regions count each language once.</p>
      </section>
      <section className="panel" aria-labelledby="regions-title">
        <h2 id="regions-title">Regions</h2>
        <DataTable label="Regions" rows={bundle.regions} columns={regionColumns} csvColumns={regionCsv} exportName="regions"
          initialSort={[{ id: "name", desc: false }]} empty="No regions." />
      </section>
      <section className="panel" aria-labelledby="countries-title">
        <h2 id="countries-title">Countries</h2>
        <DataTable label="Countries" rows={bundle.countries.filter((c) => c.languages_total > 0)} columns={countryColumns}
          csvColumns={countryCsv} exportName="countries" initialSort={[{ id: "name", desc: false }]} empty="No countries." />
      </section>
    </>
  );
}

export function LanguagesDirectory({ bundle }: { bundle: Bundle }) {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const filters = useMemo(() => parseFilters(new URLSearchParams(query)), [query]);
  const languages = useMemo(() => applyFilters(bundle, filters), [bundle, filters]);
  return (
    <>
      <section className="page-intro">
        <h1 tabIndex={-1}>Languages</h1>
        <p>Find a language and the evidence behind its resource profile.</p>
      </section>
      <FilterBar bundle={bundle} filters={filters} onChange={(f) => setParams(toParams(f), { replace: true })} />
      <section className="panel" aria-labelledby="all-langs-title">
        <h2 id="all-langs-title">{languages.length.toLocaleString("en")} languages</h2>
        <DataTable label="Languages" rows={languages} columns={languageColumns} csvColumns={languageCsv}
          exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
      </section>
    </>
  );
}
