import { useEffect, useId, useMemo, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router";

import { hrefFor, search, type SearchItem, type SearchKind } from "../data/search";

const KIND_LABEL: Record<SearchKind, string> = { language: "Language", country: "Country", region: "Region" };

// ARIA 1.2 combobox: focus stays in the input; the highlighted option is
// conveyed through aria-activedescendant.
export function SearchBox({ items }: { items: SearchItem[] }) {
  const navigate = useNavigate();
  const id = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const results = useMemo(() => search(items, query), [items, query]);
  const expanded = open && results.length > 0;

  useEffect(() => {
    if (expanded && active >= 0) document.getElementById(`${id}-opt-${active}`)?.scrollIntoView({ block: "nearest" });
  }, [expanded, active, id]);

  function choose(item: SearchItem) {
    setQuery("");
    setOpen(false);
    setActive(-1);
    navigate(hrefFor(item));
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      setActive((i) => Math.min(i + 1, results.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      setActive((i) => Math.max(i - 1, 0));
    } else if (event.key === "Enter") {
      // Dismissed or hidden suggestions must not trigger navigation.
      if (!expanded) return;
      const item = results[active >= 0 ? active : 0];
      if (item) {
        event.preventDefault();
        choose(item);
      }
    } else if (event.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  }

  return (
    <div className="search">
      <label htmlFor={`${id}-input`} className="visually-hidden">Search languages, countries and regions</label>
      <input
        id={`${id}-input`}
        className="search__input"
        type="search"
        role="combobox"
        autoComplete="off"
        placeholder="Search a language, country or region"
        aria-expanded={expanded}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={expanded && active >= 0 ? `${id}-opt-${active}` : undefined}
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onKeyDown={onKeyDown}
        onBlur={() => setOpen(false)}
      />
      <ul id={`${id}-list`} role="listbox" className="search__list" hidden={!expanded} aria-label="Search results">
        {results.map((item, i) => (
          <li
            key={`${item.kind}-${item.key}`}
            id={`${id}-opt-${i}`}
            role="option"
            aria-selected={i === active}
            className="search__option"
            onMouseDown={(e) => {
              e.preventDefault();
              choose(item);
            }}
          >
            <span>{item.label}</span>
            <span className="search__kind">{KIND_LABEL[item.kind]}</span>
          </li>
        ))}
      </ul>
      <p role="status" className="visually-hidden">
        {query.trim() ? `${results.length} result${results.length === 1 ? "" : "s"}` : ""}
      </p>
    </div>
  );
}
