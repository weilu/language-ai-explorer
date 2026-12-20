import type { ColumnDef } from "@tanstack/react-table";
import { Link } from "react-router";

import type { CsvColumn } from "../data/csv";
import { formatCount, formatShare } from "../data/format";
import type { Language } from "../data/types";
import { TierBadge } from "./TierBadge";

export const languageColumns: ColumnDef<Language, unknown>[] = [
  { accessorKey: "name", header: "Language", cell: (c) => <Link to={`/language/${c.row.original.key}`}>{c.row.original.name}</Link> },
  { accessorKey: "family", header: "Family" },
  { accessorKey: "tier", header: "Text-data level", cell: (c) => <TierBadge tier={c.row.original.tier} /> },
  { accessorKey: "words", header: "Words", sortUndefined: "last", cell: (c) => <span className="num">{formatCount(c.row.original.words)}</span> },
  { accessorKey: "speakers", header: "Speakers", sortUndefined: "last", cell: (c) => <span className="num">{formatCount(c.row.original.speakers)}</span> },
];

export const languageCsv: CsvColumn<Language>[] = [
  { key: "name", header: "Language" }, { key: "iso", header: "ISO 639-3" }, { key: "key", header: "Glottocode" },
  { key: "family", header: "Family" }, { key: "tier", header: "Text-data level" }, { key: "words", header: "Words" },
  { key: "speakers", header: "Speakers (global estimate)" }, { key: "opus_pairs", header: "OPUS sentence pairs with English (raw)" },
];

export const EMPTY_FILTERS = "No languages match these filters.";

export function shareCell(value: number | null) {
  return <span className="num">{formatShare(value)}</span>;
}
