import {
  flexRender, getCoreRowModel, getPaginationRowModel, getSortedRowModel, useReactTable,
  type ColumnDef, type SortingState,
} from "@tanstack/react-table";
import { Button, Group, Pagination, Stack, Table, Text, UnstyledButton } from "@mantine/core";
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
  // The app doesn't use the React Compiler, so TanStack's non-memoizable return value is fine.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize } },
  });
  // Sorted, before pagination: the CSV matches what the table shows.
  const visible = table.getPrePaginationRowModel().rows.map((r) => r.original);

  return (
    <Stack gap="sm">
      <Group justify="flex-end">
        <Button variant="default" size="xs" disabled={visible.length === 0}
          onClick={() => downloadCsv(`${exportName}.csv`, toCsv(visible, csvColumns))}>Download CSV</Button>
      </Group>
      {visible.length === 0 ? (
        <Text c="dimmed" py="lg">{empty}</Text>
      ) : (
        <Table.ScrollContainer minWidth={560}>
          <Table aria-label={label} highlightOnHover verticalSpacing="xs" fz="sm">
            <Table.Thead>
              {table.getHeaderGroups().map((group) => (
                <Table.Tr key={group.id}>
                  {group.headers.map((header) => {
                    const sorted = header.column.getIsSorted();
                    return (
                      <Table.Th key={header.id} scope="col" aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none"}>
                        <UnstyledButton fw={600} fz="sm" onClick={header.column.getToggleSortingHandler()}>
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          <span aria-hidden="true">{sorted === "asc" ? " ▲" : sorted === "desc" ? " ▼" : ""}</span>
                        </UnstyledButton>
                      </Table.Th>
                    );
                  })}
                </Table.Tr>
              ))}
            </Table.Thead>
            <Table.Tbody>
              {table.getRowModel().rows.map((row) => (
                <Table.Tr key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <Table.Td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</Table.Td>
                  ))}
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
      {table.getPageCount() > 1 && (
        <Pagination aria-label={`${label} pages`} total={table.getPageCount()} value={table.getState().pagination.pageIndex + 1}
          onChange={(page) => table.setPageIndex(page - 1)} size="sm"
          getControlProps={(control) => ({ "aria-label": `${control[0]!.toUpperCase()}${control.slice(1)} page` })} />
      )}
    </Stack>
  );
}
