import {
  flexRender, getCoreRowModel, getFilteredRowModel, getPaginationRowModel, getSortedRowModel, useReactTable,
  type ColumnDef, type SortingState,
} from "@tanstack/react-table";
import { useState } from "react";

import { downloadCsv, toCsv, type CsvColumn } from "../data/csv";

interface Props<T> {
  label: string;
  rows: T[];
  columns: ColumnDef<T, unknown>[];
  csvColumns: CsvColumn<T>[];
  exportName: string;
  initialSort: SortingState;
  empty: string;
  pageSize?: number;
}

export function DataTable<T>({ label, rows, columns, csvColumns, exportName, initialSort, empty, pageSize = 25 }: Props<T>) {
  const [sorting, setSorting] = useState<SortingState>(initialSort);
  const [globalFilter, setGlobalFilter] = useState("");
  // The app doesn't use the React Compiler, so TanStack's non-memoizable return value is fine.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize } },
  });
  // Filtered and sorted, before pagination: the CSV matches what the table shows.
  const visible = table.getPrePaginationRowModel().rows.map((r) => r.original);

  return (
    <div className="data-table-wrap">
      <div className="data-table__tools">
        <label className="visually-hidden" htmlFor={`${exportName}-filter`}>Filter {label}</label>
        <input id={`${exportName}-filter`} className="search__input" type="search" placeholder={`Filter ${label.toLowerCase()}`}
          value={globalFilter} onChange={(e) => setGlobalFilter(e.target.value)} />
        <button type="button" className="button" disabled={visible.length === 0}
          onClick={() => downloadCsv(`${exportName}.csv`, toCsv(visible, csvColumns))}>Download CSV</button>
      </div>
      {visible.length === 0 ? (
        <p className="empty-state muted">{empty}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table" aria-label={label}>
            <thead>
              {table.getHeaderGroups().map((group) => (
                <tr key={group.id}>
                  {group.headers.map((header) => {
                    const sorted = header.column.getIsSorted();
                    return (
                      <th key={header.id} scope="col" aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none"}>
                        <button type="button" className="sort" onClick={header.column.getToggleSortingHandler()}>
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          <span aria-hidden="true">{sorted === "asc" ? " ▲" : sorted === "desc" ? " ▼" : ""}</span>
                        </button>
                      </th>
                    );
                  })}
                </tr>
              ))}
            </thead>
            <tbody>
              {table.getRowModel().rows.map((row) => (
                <tr key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {table.getPageCount() > 1 && (
        <nav className="pager" aria-label={`${label} pages`}>
          <button type="button" className="button" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>Previous</button>
          <span className="small num">Page {table.getState().pagination.pageIndex + 1} of {table.getPageCount()}</span>
          <button type="button" className="button" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>Next</button>
        </nav>
      )}
    </div>
  );
}
