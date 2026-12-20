import { useEffect, useState } from "react";

import type { Bundle, Country, Language, Manifest, QaCount, Region, Source } from "./types";

export const SCHEMA_VERSION = "1";
// Relative to the page so the site works under any Posit Connect content path.
const DATA = "./data/";

export type BundleState =
  | { status: "loading" }
  | { status: "error"; error: string }
  | { status: "ready"; bundle: Bundle };

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(DATA + path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return (await response.json()) as T;
}

export async function loadBundle(): Promise<Bundle> {
  const [manifest, languages, countries, regions, sources, qa] = await Promise.all([
    getJson<Manifest>("manifest.json"),
    getJson<Language[]>("languages.json"),
    getJson<Country[]>("countries.json"),
    getJson<Region[]>("regions.json"),
    getJson<Source[]>("sources.json"),
    getJson<QaCount[]>("qa-summary.json"),
  ]);
  if (manifest.schema_version !== SCHEMA_VERSION) {
    throw new Error(`data schema ${manifest.schema_version} is not supported (expected ${SCHEMA_VERSION})`);
  }
  return { manifest, languages, countries, regions, sources, qa };
}

export function useBundle(): BundleState {
  const [state, setState] = useState<BundleState>({ status: "loading" });
  useEffect(() => {
    let active = true;
    loadBundle().then(
      (bundle) => active && setState({ status: "ready", bundle }),
      (error: unknown) => active && setState({ status: "error", error: String(error) }),
    );
    return () => {
      active = false;
    };
  }, []);
  return state;
}
