import { Button, Group, Paper, Stack, Tabs, VisuallyHidden } from "@mantine/core";
import type { ColumnDef } from "@tanstack/react-table";
import { useMemo, useState } from "react";
import { Link } from "react-router";

import { DataTable } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { FilterBar } from "../components/FilterBar";
import { Flow } from "../components/Flow";
import { EMPTY_FILTERS, languageCsv, languageColumns, shareCell } from "../components/columns";
import { LevelKey, SpeakersRow, WhyItMatters } from "../components/Story";
import { useTransferExample } from "../components/useTransferExample";
import { useUrlFilters } from "../components/useUrlFilters";
import { summarise } from "../data/aggregate";
import type { CsvColumn } from "../data/csv";
import { applyFilters } from "../data/filters";
import { TIER_LABEL, formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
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

type Tab = "regions" | "countries" | "languages";
const TABS: { id: Tab; label: string }[] = [
  { id: "regions", label: "Regions" },
  { id: "countries", label: "Countries" },
  { id: "languages", label: "Languages" },
];

function geoRows(bundle: Bundle, inView: Language[]) {
  const byCountry = new Map<string, Language[]>();
  for (const l of inView) for (const c of l.countries) byCountry.set(c, [...(byCountry.get(c) ?? []), l]);
  const countries: GeoRow[] = bundle.countries
    .filter((c) => byCountry.has(c.key))
    .map((c) => {
      const langs = byCountry.get(c.key)!;
      const pop = c.population;
      const usable = hasCensusShare(pop);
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
  { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => shareCell(c.row.original.lowShare) },
  {
    accessorKey: "populationShare", header: "Population affected", sortUndefined: "last",
    cell: ({ row: { original: r } }) => r.populationShare === null ? "—" : (
      <span className="num">{r.censusPartial && "at least "}{formatShare(r.populationShare)} <span className="small muted">(census {r.censusYear}{r.censusPartial ? ", partial coverage" : ""})</span></span>
    ),
  },
];
const regionColumns: ColumnDef<GeoRow, unknown>[] = [
  { accessorKey: "name", header: "Region", cell: (c) => <Link to={`/region/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "languages", header: "Languages in view", cell: (c) => <span className="num">{c.row.original.languages}</span> },
  { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => shareCell(c.row.original.lowShare) },
];
const geoCsv: CsvColumn<GeoRow>[] = [
  { key: "name", header: "Name" }, { key: "region", header: "Region" }, { key: "languages", header: "Languages in view" },
  { key: "lowShare", header: "Low-resource share" }, { key: "populationShare", header: "Population affected share" },
  { key: "censusYear", header: "Census year" }, { key: "censusPartial", header: "Census coverage below 80%" },
];

export function Overview({ bundle }: { bundle: Bundle }) {
  const [urlFilters, setFilters] = useUrlFilters();
  // Level and family links from other pages are ignored here; the story is about places.
  const filters = useMemo(() => ({ region: urlFilters.region, country: urlFilters.country }), [urlFilters.region, urlFilters.country]);
  const [tab, setTab] = useState<Tab>("regions");

  const inView = useMemo(() => applyFilters(bundle, filters), [bundle, filters]);
  const { countries, regions } = useMemo(() => geoRows(bundle, inView), [bundle, inView]);
  const singleCountry = filters.country ? bundle.countries.find((c) => c.key === filters.country) : undefined;
  const census = singleCountry?.population;
  const transfer = useTransferExample(bundle, inView);
  // BYOL's Malawi example only fits views that include Malawi; a country with a
  // usable census gets its own figure instead.
  const example = singleCountry
    ? hasCensusShare(census) && (
      <>In {singleCountry.name}, <strong>{census.status === "partial" && "at least "}{formatShare(census.share_low_or_very_low)}</strong> of people with a stated language in
        the {census.census_year} census reported a low- or extreme-low-resource language.</>
    )
    : (!filters.region || filters.region === "SSF") && (
      <>In Malawi, English is an official language, yet <strong>fewer than 4%</strong> of people speak it; everyday life runs on
        Chichewa.</>
    );

  return (
    <>
      {/* The site title already names the page; the heading stays for screen readers and focus after navigation. */}
      <VisuallyHidden component="h1" tabIndex={-1}>Where language data for AI is scarce</VisuallyHidden>
      <FilterBar bundle={bundle} filters={filters} onChange={setFilters} placeOnly />
      {inView.length === 0 ? (
        <section className="panel">
          <EmptyState title={EMPTY_FILTERS.replace(".", "")}>
            <Button variant="default" onClick={() => setFilters({})}>Clear filters</Button>
          </EmptyState>
        </section>
      ) : (
        <>
          <Stack component="section" aria-label="Why this matters" gap="sm"><WhyItMatters example={example} transfer={transfer} /></Stack>
          <Paper component="section" aria-label="Languages by measurement and level" withBorder p="lg" radius="md">
            <Stack gap="lg"><LevelKey /><Flow languages={inView} /></Stack>
          </Paper>
          <SpeakersRow languages={inView} />
        </>
      )}
      <section className="panel" aria-labelledby="tables-title">
        <Tabs value={tab} onChange={(t) => t && setTab(t as Tab)} keepMounted={false}>
          <Group justify="space-between" align="center" mb="sm">
            <h2 id="tables-title">Explore the data</h2>
            <Tabs.List aria-label="Table">
              {TABS.map((t) => <Tabs.Tab key={t.id} value={t.id}>{t.label}</Tabs.Tab>)}
            </Tabs.List>
          </Group>
          <Tabs.Panel value="regions">
            <DataTable label="Regions" rows={regions} columns={regionColumns} csvColumns={geoCsv}
              exportName="regions" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
          </Tabs.Panel>
          <Tabs.Panel value="countries">
            <DataTable label="Countries" rows={countries} columns={countryColumns} csvColumns={geoCsv}
              exportName="countries" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
          </Tabs.Panel>
          <Tabs.Panel value="languages">
            <DataTable label="Languages" rows={inView} columns={languageColumns} csvColumns={languageCsv}
              exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
          </Tabs.Panel>
        </Tabs>
        <p className="small muted">
          Low-resource shares count languages with a measured resource level ({Object.values(TIER_LABEL).slice(0, 4).join(", ").toLowerCase()}).
          Population shares are national census figures (people whose census language is low-resource, out of everyone
          with a stated language); they don’t change with the language filters.
        </p>
      </section>
    </>
  );
}
