import { Group, Select, Text, type ComboboxItem, type OptionsFilter } from "@mantine/core";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";

import { hrefFor, search, type SearchItem, type SearchKind } from "../data/search";

const KIND_LABEL: Record<SearchKind, string> = { language: "Language", country: "Country", region: "Region" };
const valueOf = (item: SearchItem) => `${item.kind}/${item.key}`;

// Picking a result navigates and clears the box, so it never holds a value.
export function SearchBox({ items }: { items: SearchItem[] }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const byValue = useMemo(() => new Map(items.map((item) => [valueOf(item), item])), [items]);
  const data = useMemo(() => items.map((item) => ({ value: valueOf(item), label: item.label })), [items]);
  // Mantine's own filter is a substring match; ours ranks codes and name prefixes first.
  const filter: OptionsFilter = ({ search: q }) =>
    search(items, q).map((item) => ({ value: valueOf(item), label: item.label }));

  return (
    <Select
      aria-label="Search languages, countries and regions"
      placeholder="Search a language, country or region"
      data={data}
      value={null}
      searchable
      searchValue={query}
      onSearchChange={setQuery}
      filter={filter}
      selectFirstOptionOnChange
      nothingFoundMessage={query.trim() ? "No matches" : undefined}
      rightSection={<span />}
      onChange={(value) => {
        const item = value ? byValue.get(value) : undefined;
        if (!item) return;
        setQuery("");
        navigate(hrefFor(item));
      }}
      renderOption={({ option }: { option: ComboboxItem }) => (
        <Group justify="space-between" wrap="nowrap" w="100%">
          <span>{option.label}</span>
          <Text span size="xs" c="dimmed">{KIND_LABEL[byValue.get(option.value)!.kind]}</Text>
        </Group>
      )}
    />
  );
}
