import { Anchor, Button, Group, Paper, Stack, Tabs, VisuallyHidden } from "@mantine/core";
import type { ColumnDef } from "@tanstack/react-table";
import { useMemo, useState } from "react";

import { DataTable } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { FilterBar } from "../components/FilterBar";
import { Flow } from "../components/Flow";
import { EMPTY_FILTERS, languageCsv, languageColumns, shareCell } from "../components/columns";
import { LevelKey, WhyItMatters } from "../components/Story";
import { ScatterChart } from "../components/ScatterChart";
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

// The geography tab is one level below the selection: regions, then countries;
// a selected country has only its languages.
type View = "geo" | "languages";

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

// Picking a region or country narrows the selection rather than leaving the page.
function nameCell(onSelect: (key: string) => void) {
  return (c: { row: { original: GeoRow } }) => (
    <Anchor component="button" type="button" fz="sm" onClick={() => onSelect(c.row.original.key)}>{c.row.original.name}</Anchor>
  );
}

function countryColumns(onSelect: (key: string) => void): ColumnDef<GeoRow, unknown>[] {
  return [
    { accessorKey: "name", header: "Country", cell: nameCell(onSelect) },
    { accessorKey: "languages", header: "Languages in view", cell: (c) => <span className="num">{c.row.original.languages}</span> },
    { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => shareCell(c.row.original.lowShare) },
    {
      accessorKey: "populationShare", header: "Population affected", sortUndefined: "last",
      cell: ({ row: { original: r } }) => r.populationShare === null ? "—" : (
        <span className="num">{r.censusPartial && "at least "}{formatShare(r.populationShare)} <span className="small muted">(census {r.censusYear}{r.censusPartial ? ", partial coverage" : ""})</span></span>
      ),
    },
  ];
}

function regionColumns(onSelect: (key: string) => void): ColumnDef<GeoRow, unknown>[] {
  return [
    { accessorKey: "name", header: "Region", cell: nameCell(onSelect) },
    { accessorKey: "languages", header: "Languages in view", cell: (c) => <span className="num">{c.row.original.languages}</span> },
    { accessorKey: "lowShare", header: "Low-resource share", sortUndefined: "last", cell: (c) => shareCell(c.row.original.lowShare) },
  ];
}

const geoCsv: CsvColumn<GeoRow>[] = [
  { key: "name", header: "Name" }, { key: "region", header: "Region" }, { key: "languages", header: "Languages in view" },
  { key: "lowShare", header: "Low-resource share" }, { key: "populationShare", header: "Population affected share" },
  { key: "censusYear", header: "Census year" }, { key: "censusPartial", header: "Census coverage below 80%" },
];

export function Overview({ bundle }: { bundle: Bundle }) {
  const [urlFilters, setFilters] = useUrlFilters();
  // Level and family links from other pages are ignored here; the story is about places.
  const filters = useMemo(() => ({ region: urlFilters.region, country: urlFilters.country }), [urlFilters.region, urlFilters.country]);
  const [view, setView] = useState<View>("geo");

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
      {/* The selection scopes every chart and table below, so it stays in view. */}
      <Paper withBorder shadow="xs" p="sm" radius="md" pos="sticky" top={8} style={{ zIndex: 10 }}>
        <FilterBar bundle={bundle} filters={filters} onChange={setFilters} placeOnly />
      </Paper>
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
            <Stack gap="lg"><Flow languages={inView} /><LevelKey /></Stack>
          </Paper>
          <Paper withBorder p="lg" radius="md"><ScatterChart languages={inView} /></Paper>
        </>
      )}
      <section className="panel" aria-labelledby="tables-title">
        {filters.country ? (
          <>
            <h2 id="tables-title">Languages in {singleCountry?.name}</h2>
            <DataTable label="Languages" rows={inView} columns={languageColumns} csvColumns={languageCsv}
              exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
          </>
        ) : (
          <Tabs value={view} onChange={(v) => v && setView(v as View)} keepMounted={false}>
            <Group justify="space-between" align="center" mb="sm">
              <h2 id="tables-title">Explore the data</h2>
              <Tabs.List aria-label="Table">
                <Tabs.Tab value="geo">{filters.region ? "Countries" : "Regions"}</Tabs.Tab>
                <Tabs.Tab value="languages">Languages</Tabs.Tab>
              </Tabs.List>
            </Group>
            <Tabs.Panel value="geo">
              {filters.region ? (
                <DataTable label="Countries" rows={countries} columns={countryColumns((country) => setFilters({ ...filters, country }))}
                  csvColumns={geoCsv} exportName="countries" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
              ) : (
                <DataTable label="Regions" rows={regions} columns={regionColumns((region) => setFilters({ region }))}
                  csvColumns={geoCsv} exportName="regions" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
              )}
            </Tabs.Panel>
            <Tabs.Panel value="languages">
              <DataTable label="Languages" rows={inView} columns={languageColumns} csvColumns={languageCsv}
                exportName="languages" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
            </Tabs.Panel>
          </Tabs>
        )}
        <p className="small muted">
          Low-resource shares count languages with a measured resource level ({Object.values(TIER_LABEL).slice(0, 4).join(", ").toLowerCase()}).
          Population shares are national census figures (people whose census language is low-resource, out of everyone
          with a stated language); they don’t change with the language filters.
        </p>
      </section>
    </>
  );
}
