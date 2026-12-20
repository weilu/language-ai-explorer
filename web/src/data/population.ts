import type { Population } from "./types";

// Shares are published only for tabulations the pipeline marked usable.
export type UsablePopulation = Population & { status: "available" | "partial" };

export function hasCensusShare(population: Population | null | undefined): population is UsablePopulation {
  return Boolean(population && (population.status === "available" || population.status === "partial"));
}
