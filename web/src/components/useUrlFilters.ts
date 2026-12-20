import { useMemo } from "react";
import { useSearchParams } from "react-router";

import { parseFilters, toParams, type Filters } from "../data/filters";

// Filters live in the URL so filtered views can be shared and survive reload.
export function useUrlFilters(): [Filters, (filters: Filters) => void] {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const filters = useMemo(() => parseFilters(new URLSearchParams(query)), [query]);
  return [filters, (next) => setParams(toParams(next), { replace: true })];
}
