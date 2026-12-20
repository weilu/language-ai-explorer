import type { Population } from "./types";

// Shares are published only for tabulations the pipeline marked usable.
export function hasCensusShare(population: Population | null | undefined): population is Population {
  return Boolean(population && (population.status === "available" || population.status === "partial"));
}
