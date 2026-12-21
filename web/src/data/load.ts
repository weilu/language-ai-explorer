import { useEffect, useState } from "react";

import type { Bundle, Country, Language, LanguageDetail, Manifest, QaCount, Region, Source } from "./types";

export const SCHEMA_VERSION = "1";
// Relative to the page so the site works under any Posit Connect content path.
const DATA = "./data/";

export type BundleState =
  | { status: "loading" }
  | { status: "error"; error: string }
  | { status: "ready"; bundle: Bundle };

export async function getJson<T>(path: string): Promise<T> {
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

export type DetailState =
  | { status: "loading" }
  | { status: "error"; error: string }
  | { status: "ready"; detail: LanguageDetail };

export function useLanguageDetail(key: string | undefined): DetailState & { retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  // Results are tagged with their request, so a new key or retry reads as
  // loading until its own response arrives.
  const request = `${key}#${attempt}`;
  const [result, setResult] = useState<{ request: string; state: DetailState } | null>(null);
  useEffect(() => {
    if (!key) return;
    let active = true;
    getJson<LanguageDetail>(`lang/${key}.json`).then(
      (detail) => active && setResult({ request, state: { status: "ready", detail } }),
      (error: unknown) => active && setResult({ request, state: { status: "error", error: String(error) } }),
    );
    return () => {
      active = false;
    };
  }, [key, request]);
  const state: DetailState = result?.request === request ? result.state : { status: "loading" };
  return { ...state, retry: () => setAttempt((n) => n + 1) };
}
