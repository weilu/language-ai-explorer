import { useId, useState } from "react";

import type { Filters } from "../data/filters";
import { hasFilters } from "../data/filters";
import { TIERS, TIER_LABEL } from "../data/format";
import type { Bundle } from "../data/types";

interface Option { key: string; name: string }

// A native text input with a datalist: the browser supplies the type-ahead,
// so long lists stay searchable without a custom combobox.
function NameFilter({ id, label, placeholder, options, value, onSelect }: {
  id: string; label: string; placeholder: string; options: Option[]; value: string | undefined; onSelect: (key: string | undefined) => void;
}) {
  // Text being typed that doesn't name an option yet; null shows the applied filter.
  const [draft, setDraft] = useState<string | null>(null);
  const selected = options.find((o) => o.key === value)?.name ?? "";
  const change = (text: string) => {
    const match = options.find((o) => o.name.toLowerCase() === text.trim().toLowerCase());
    if (match || !text.trim()) {
      setDraft(null);
      onSelect(match?.key);
    } else {
      setDraft(text);
    }
  };
  return (
    <div className="filters__field">
      <label htmlFor={id}>{label}</label>
      <input id={id} list={`${id}-options`} type="text" autoComplete="off" placeholder={placeholder}
        value={draft ?? selected} onChange={(e) => change(e.target.value)} onBlur={() => setDraft(null)} />
      <datalist id={`${id}-options`}>
        {options.map((o) => <option key={o.key} value={o.name} />)}
      </datalist>
    </div>
  );
}

export function FilterBar({ bundle, filters, onChange }: { bundle: Bundle; filters: Filters; onChange: (f: Filters) => void }) {
  const countries = bundle.countries
    .filter((c) => !filters.region || c.region_code === filters.region)
    .sort((a, b) => a.name.localeCompare(b.name));
  const families = [...new Set(bundle.languages.map((l) => l.family))].sort().map((f) => ({ key: f, name: f }));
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
      <NameFilter id={`${id}-country`} label="Country" placeholder="All countries" options={countries}
        value={filters.country} onSelect={(country) => onChange({ ...filters, country })} />
      <div className="filters__field">
        <label htmlFor={`${id}-tier`}>Resource level</label>
        <select id={`${id}-tier`} value={filters.tier ?? ""} onChange={(e) => onChange({ ...filters, tier: (e.target.value || undefined) as Filters["tier"] })}>
          <option value="">All levels</option>
          {TIERS.map((t) => <option key={t} value={t}>{TIER_LABEL[t]}</option>)}
        </select>
      </div>
      <NameFilter id={`${id}-family`} label="Language family" placeholder="All families" options={families}
        value={filters.family} onSelect={(family) => onChange({ ...filters, family })} />
      <button type="button" className="button button--quiet" disabled={!hasFilters(filters)} onClick={() => onChange({})}>Clear filters</button>
    </form>
  );
}
