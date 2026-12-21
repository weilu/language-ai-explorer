import { Button, Group, Select } from "@mantine/core";

import type { Filters } from "../data/filters";
import { hasFilters } from "../data/filters";
import { TIERS, TIER_LABEL } from "../data/format";
import type { Bundle } from "../data/types";

const FIELD = { flex: "1 1 11rem", miw: 0 } as const;

// The Overview tells a story about places, so it shows only the place filters.
export function FilterBar({ bundle, filters, onChange, placeOnly = false }: {
  bundle: Bundle; filters: Filters; onChange: (f: Filters) => void; placeOnly?: boolean;
}) {
  const regions = [...bundle.regions].sort((a, b) => a.name.localeCompare(b.name)).map((r) => ({ value: r.key, label: r.name }));
  const countries = bundle.countries
    .filter((c) => !filters.region || c.region_code === filters.region)
    .sort((a, b) => a.name.localeCompare(b.name))
    .map((c) => ({ value: c.key, label: c.name }));
  const families = [...new Set(bundle.languages.map((l) => l.family))].sort();
  const tiers = TIERS.map((t) => ({ value: t, label: TIER_LABEL[t] }));
  return (
    <form aria-label="Filters" onSubmit={(e) => e.preventDefault()}>
      <Group align="flex-end" gap="sm" wrap="wrap">
        <Select {...FIELD} label="Region" placeholder="All regions" data={regions} clearable
          value={filters.region ?? null} onChange={(region) => onChange({ ...filters, region: region ?? undefined, country: undefined })} />
        <Select {...FIELD} label="Country" placeholder="All countries" data={countries} searchable clearable
          nothingFoundMessage="No matching country"
          value={filters.country ?? null} onChange={(country) => onChange({ ...filters, country: country ?? undefined })} />
        {!placeOnly && <Select {...FIELD} label="Resource level" placeholder="All levels" data={tiers} clearable
          value={filters.tier ?? null} onChange={(tier) => onChange({ ...filters, tier: (tier ?? undefined) as Filters["tier"] })} />}
        {!placeOnly && <Select {...FIELD} label="Language family" placeholder="All families" data={families} searchable clearable
          nothingFoundMessage="No matching family"
          value={filters.family ?? null} onChange={(family) => onChange({ ...filters, family: family ?? undefined })} />}
        <Button variant="default" disabled={!hasFilters(filters)} onClick={() => onChange({})}>Clear filters</Button>
      </Group>
    </form>
  );
}
