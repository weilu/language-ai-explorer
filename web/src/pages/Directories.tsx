import { useMemo } from "react";

import { DataTable } from "../components/DataTable";
import { FilterBar } from "../components/FilterBar";
import { EMPTY_FILTERS, languageCsv, languageColumns } from "../components/columns";
import { useUrlFilters } from "../components/useUrlFilters";
import { applyFilters } from "../data/filters";
import type { Bundle } from "../data/types";

export function LanguagesDirectory({ bundle }: { bundle: Bundle }) {
  const [filters, setFilters] = useUrlFilters();
  const languages = useMemo(() => applyFilters(bundle, filters), [bundle, filters]);
  return (
    <>
      <section className="page-intro">
        <h1 tabIndex={-1}>Languages</h1>
        <p>Find a language and the evidence behind its resource profile.</p>
      </section>
      <FilterBar bundle={bundle} filters={filters} onChange={setFilters} />
      <section className="panel" aria-labelledby="all-langs-title">
        <h2 id="all-langs-title">{languages.length.toLocaleString("en")} language{languages.length === 1 ? "" : "s"}</h2>
        <DataTable label="Languages" rows={languages} columns={languageColumns} csvColumns={languageCsv}
          exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
      </section>
    </>
  );
}
