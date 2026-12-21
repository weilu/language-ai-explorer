import { Anchor, Box, Button, Group, Paper, Stack, Tabs, VisuallyHidden } from "@mantine/core";
import type { ColumnDef } from "@tanstack/react-table";
import { useMemo, useState } from "react";

import { CensusPanel } from "../components/CensusPanel";
import { DataTable } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { FilterBar } from "../components/FilterBar";
import { Flow } from "../components/Flow";
import { EMPTY_FILTERS, languageCsv, languageColumns } from "../components/columns";
import { LevelKey, WhyItMatters } from "../components/Story";
import { ScatterChart } from "../components/ScatterChart";
import { useTransferExample } from "../components/useTransferExample";
import { useUrlFilters } from "../components/useUrlFilters";
import { isMeasured } from "../data/aggregate";
import type { CsvColumn } from "../data/csv";
import { applyFilters, type Filters } from "../data/filters";
import { formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
import type { Bundle, Language } from "../data/types";

interface GeoRow {
  key: string;
  name: string;
  region: string;
  languages: number;
  measured: number;
  low: number;
  extremeLow: number;
  populationShare: number | null;
  censusYear: number | null;
  censusPartial: boolean;
}

// The geography tab is one level below the selection: regions, then countries;
// a selected country has only its languages.
type View = "geo" | "languages";

// Counts on the flow chart's basis: measured means both a word count and a speaker estimate.
function counts(langs: Language[]) {
  const measured = langs.filter(isMeasured);
  return {
    languages: langs.length, measured: measured.length,
    low: measured.filter((l) => l.tier === "low" || l.tier === "very_low").length,
    extremeLow: measured.filter((l) => l.tier === "very_low").length,
  };
}

function geoRows(bundle: Bundle, inView: Language[], region?: string) {
  const byCountry = new Map<string, Language[]>();
  for (const l of inView) for (const c of l.countries) byCountry.set(c, [...(byCountry.get(c) ?? []), l]);
  const countries: GeoRow[] = bundle.countries
    // Languages in a region are also spoken outside it; list only the region's countries.
    .filter((c) => byCountry.has(c.key) && (!region || c.region_code === region))
    .map((c) => {
      const pop = c.population;
      const usable = hasCensusShare(pop);
      return { key: c.key, name: c.name, region: c.region_name, ...counts(byCountry.get(c.key)!),
        populationShare: usable ? pop.share_low_or_very_low : null,
        censusYear: usable ? pop.census_year : null, censusPartial: Boolean(usable && pop.status === "partial") };
    });
  const regions: GeoRow[] = bundle.regions
    .map((r) => {
      const members = new Set(r.countries);
      // A language spoken in several countries of the region counts once.
      const langs = inView.filter((l) => l.countries.some((c) => members.has(c)));
      return { key: r.key, name: r.name, region: r.name, ...counts(langs), populationShare: null, censusYear: null, censusPartial: false };
    })
    .filter((r) => r.languages > 0);
  return { countries, regions };
}

const ofMeasured = (n: number, r: GeoRow) => (
  <span className="num">{n.toLocaleString("en")} ({formatShare(r.measured ? n / r.measured : null)})</span>
);

function countColumns(): ColumnDef<GeoRow, unknown>[] {
  return [
    { accessorKey: "languages", header: "Languages", cell: (c) => <span className="num">{c.row.original.languages.toLocaleString("en")}</span> },
    { accessorKey: "measured", header: "Measured", cell: (c) => <span className="num">{c.row.original.measured.toLocaleString("en")}</span> },
    { accessorKey: "low", header: "Low-resource", cell: (c) => ofMeasured(c.row.original.low, c.row.original) },
    { accessorKey: "extremeLow", header: "Extreme-low", cell: (c) => ofMeasured(c.row.original.extremeLow, c.row.original) },
  ];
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
    ...countColumns(),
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
    ...countColumns(),
  ];
}

const geoCsv: CsvColumn<GeoRow>[] = [
  { key: "name", header: "Name" }, { key: "region", header: "Region" }, { key: "languages", header: "Languages" },
  { key: "measured", header: "Measured" }, { key: "low", header: "Low-resource (measured)" },
  { key: "extremeLow", header: "Extreme-low (measured)" }, { key: "populationShare", header: "Population affected share" },
  { key: "censusYear", header: "Census year" }, { key: "censusPartial", header: "Census coverage below 80%" },
];

export function Overview({ bundle }: { bundle: Bundle }) {
  const [urlFilters, setFilters] = useUrlFilters();
  // Level and family links from other pages are ignored here; the story is about places.
  const filters = useMemo(() => ({ region: urlFilters.region, country: urlFilters.country }), [urlFilters.region, urlFilters.country]);
  const [view, setView] = useState<View>("geo");

  const inView = useMemo(() => applyFilters(bundle, filters), [bundle, filters]);
  const { countries, regions } = useMemo(() => geoRows(bundle, inView, filters.region), [bundle, inView, filters.region]);
  const singleCountry = filters.country ? bundle.countries.find((c) => c.key === filters.country) : undefined;
  const selectedRegion = filters.region ? bundle.regions.find((r) => r.key === filters.region) : undefined;
  // A pick in the table changes the story above it, so return to the top to show it.
  const select = (next: Filters) => {
    setFilters(next);
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
  };
  const census = singleCountry?.population;
  const transfer = useTransferExample(bundle, inView);
  // BYOL's Malawi example only fits views that include Malawi; a country with a
  // usable census gets its own figure instead.
  const example = singleCountry
    ? hasCensusShare(census) && (
      <>In {singleCountry.name}, <strong>{census.status === "partial" && "at least "}{formatShare(census.share_low_or_very_low)}</strong> of
        people with a stated language in the {census.census_year} census reported a low- or extreme-low-resource language
        {census.status === "partial" && ` (only ${formatShare(census.coverage)} of them could be matched to a classified language)`}.</>
    )
    : (!filters.region || filters.region === "SSF") && (
      <>In Malawi, English is an official language, yet <strong>fewer than 4%</strong> of people speak it; Chichewa dominates
        everyday communication.</>
    );

  return (
    <>
      {/* The site title already names the page; the heading stays for screen readers and focus after navigation. */}
      <VisuallyHidden component="h1" tabIndex={-1}>Where language data for AI is scarce</VisuallyHidden>
      {/* The selection scopes every chart and table below, so it stays in view. */}
      {/* The gradient below the card fades content out as it scrolls underneath. */}
      <Box pos="sticky" top={0} pt={8} pb={20} mb={-12} style={{
        zIndex: 10, background: "linear-gradient(to bottom, var(--mantine-color-body) 70%, transparent)",
      }}>
        <Paper withBorder shadow="sm" p="sm" radius="md">
          <FilterBar bundle={bundle} filters={filters} onChange={setFilters} placeOnly />
        </Paper>
      </Box>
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
          <Paper withBorder p="lg" radius="md"><ScatterChart languages={inView} all={bundle.languages} /></Paper>
        </>
      )}
      {singleCountry && <CensusPanel population={singleCountry.population} />}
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
              <h2 id="tables-title">{selectedRegion ? `Countries in ${selectedRegion.name}` : "By region"}</h2>
              <Tabs.List aria-label="Table">
                <Tabs.Tab value="geo">{filters.region ? "Countries" : "Regions"}</Tabs.Tab>
                <Tabs.Tab value="languages">Languages</Tabs.Tab>
              </Tabs.List>
            </Group>
            <Tabs.Panel value="geo">
              {filters.region ? (
                <DataTable label="Countries" rows={countries} columns={countryColumns((country) => select({ ...filters, country }))}
                  csvColumns={geoCsv} exportName="countries" initialSort={[{ id: "name", desc: false }]} empty={EMPTY_FILTERS} />
              ) : (
                <DataTable label="Regions" rows={regions} columns={regionColumns((region) => select({ region }))}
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
          Measured languages have both a web-text count and a speaker estimate; low-resource (under 2 billion words) and
          extreme-low (under 5 million) are counted among them. Population shares are national census figures (people
          whose census language is low-resource, out of everyone with a stated language).
        </p>
      </section>
    </>
  );
}
