import { useId } from "react";

import type { Filters } from "../data/filters";
import { hasFilters } from "../data/filters";
import { TIERS, TIER_LABEL } from "../data/format";
import type { Bundle } from "../data/types";

export function FilterBar({ bundle, filters, onChange }: { bundle: Bundle; filters: Filters; onChange: (f: Filters) => void }) {
  const countries = bundle.countries
    .filter((c) => !filters.region || c.region_code === filters.region)
    .sort((a, b) => a.name.localeCompare(b.name));
  const families = [...new Set(bundle.languages.map((l) => l.family))].sort();
  const id = useId();
  return (
    <form className="filters" aria-label="Filters" onSubmit={(e) => e.preventDefault()}>
      <div className="filters__field">
        <label htmlFor={`${id}-region`}>Region</label>
        <select id={`${id}-region`} value={filters.region ?? ""} onChange={(e) => onChange({ ...filters, region: e.target.value || undefined, country: undefined })}>
          <option value="">All regions</option>
          {[...bundle.regions].sort((a, b) => a.name.localeCompare(b.name)).map((r) => (
            <option key={r.key} value={r.key}>{r.name}</option>
          ))}
        </select>
      </div>
      <div className="filters__field">
        <label htmlFor={`${id}-country`}>Country</label>
        <select id={`${id}-country`} value={filters.country ?? ""} onChange={(e) => onChange({ ...filters, country: e.target.value || undefined })}>
          <option value="">All countries</option>
          {countries.map((c) => <option key={c.key} value={c.key}>{c.name}</option>)}
        </select>
      </div>
      <div className="filters__field">
        <label htmlFor={`${id}-tier`}>Text-data level</label>
        <select id={`${id}-tier`} value={filters.tier ?? ""} onChange={(e) => onChange({ ...filters, tier: (e.target.value || undefined) as Filters["tier"] })}>
          <option value="">All levels</option>
          {TIERS.map((t) => <option key={t} value={t}>{TIER_LABEL[t]}</option>)}
        </select>
      </div>
      <div className="filters__field">
        <label htmlFor={`${id}-family`}>Language family</label>
        <select id={`${id}-family`} value={filters.family ?? ""} onChange={(e) => onChange({ ...filters, family: e.target.value || undefined })}>
          <option value="">All families</option>
          {families.map((f) => <option key={f} value={f}>{f}</option>)}
        </select>
      </div>
      <button type="button" className="button" disabled={!hasFilters(filters)} onClick={() => onChange({})}>Clear filters</button>
    </form>
  );
}
