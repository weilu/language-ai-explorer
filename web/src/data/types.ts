// Mirrors the publication bundle written by pipeline/src/lae_pipeline/export.py
// (schema_version "1"). Field names are copied, not renamed.

export type Tier = "very_low" | "low" | "medium" | "high" | "unknown";

export type UnplottedReason = "no_word_count" | "zero_words" | "no_speaker_estimate";

export interface Language {
  key: string;
  name: string;
  iso: string | null;
  macrolanguage: string | null;
  family: string;
  tier: Tier;
  words: number | null;
  speakers: number | null;
  opus_pairs: number | null;
  plottable: boolean;
  unplotted_reason: UnplottedReason | null;
  countries: string[];
  joshi_class: number | null;
  nllb2022_level: string | null;
  omt_level: string | null;
  equate_ai_resources: number | null;
  missing?: Record<string, string>;
}

export type PopulationStatus =
  | "available"
  | "partial"
  | "low_coverage"
  | "not_mutually_exclusive"
  | "combined_categories"
  | "not_person_count"
  | "subgroup_only"
  | "inconsistent_counts";

export interface Population {
  country_key: string;
  census_year: number;
  total: number;
  not_stated: number;
  low_or_very_low: number;
  unknown_tier: number;
  unmatched: number;
  coverage: number | null;
  share_low_or_very_low: number | null;
  status: PopulationStatus;
  footnotes: string;
  release_id: string;
}

export interface Country {
  key: string;
  iso2: string;
  name: string;
  region_code: string;
  region_name: string;
  languages_total: number;
  low_share: number | null;
  population: Population | null;
}

export interface Region {
  key: string;
  name: string;
  countries: string[];
  languages_total: number;
  low_share: number | null;
}

export interface Source {
  source_id: string;
  name: string;
  url: string;
  license: string;
  redistributable: boolean;
  release_version: string;
  retrieved_at: string;
  sha256: string;
  citation: string;
}

export interface QaCount {
  source_id: string;
  issue_type: string;
  count: number;
}

export interface Manifest {
  release_id: string;
  built_at: string;
  mode: "production" | "fixture";
  schema_version: string;
  withheld: Record<string, string>;
  default_missing_reason: string;
  sources: Source[];
  files: Record<string, string>;
}

export interface Neighbour {
  key: string;
  name: string;
  distance: number;
  shared_features: number;
  total_features: number;
}

export interface LanguageDetail {
  key: string;
  aes_status: string | null;
  classification_path: string[];
  scripts: Record<string, number>;
  byol_cluster: number | null;
  opus_corpora: OpusCorpus[] | null;
  equate: Record<string, number | string | null> | null;
  equate_missing: Record<string, string> | null;
  similarity: Record<string, Neighbour[]>;
  relatives: { key: string; name: string; shared_ancestor: string; depth: number }[];
  census: { country: string; year: number; label: string; population: number }[];
}

export interface OpusCorpus {
  corpus: string;
  version: string;
  alignment_pairs: number | null;
  source_tokens: number | null;
  target_tokens: number | null;
}

export interface Bundle {
  manifest: Manifest;
  languages: Language[];
  countries: Country[];
  regions: Region[];
  sources: Source[];
  qa: QaCount[];
}
