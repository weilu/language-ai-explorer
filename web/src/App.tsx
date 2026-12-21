import { Button } from "@mantine/core";
import { Navigate, Route, Routes, useParams } from "react-router";

import { EmptyState } from "./components/EmptyState";
import { Layout } from "./components/Layout";
import { SearchBox } from "./components/SearchBox";
import { useBundle } from "./data/load";
import { buildSearchItems } from "./data/search";
import type { Bundle } from "./data/types";
import { LanguagesDirectory } from "./pages/Directories";
import { LanguageProfile } from "./pages/LanguageProfile";
import { Methodology } from "./pages/Methodology";
import { NotFound } from "./pages/NotFound";
import { Overview } from "./pages/Overview";

function SelectionRedirect({ bundle, kind }: { bundle: Bundle; kind: "country" | "region" }) {
  const { iso3, code } = useParams();
  const key = kind === "country" ? iso3 : code;
  const known = kind === "country" ? bundle.countries.some((c) => c.key === key) : bundle.regions.some((r) => r.key === key);
  if (!known) return <NotFound what={kind === "country" ? "Country" : "Region"} />;
  return <Navigate to={`/?${kind}=${key}`} replace />;
}

export default function App() {
  const state = useBundle();
  if (state.status === "loading") {
    return <p className="page" role="status">Loading data…</p>;
  }
  if (state.status === "error") {
    return (
      <main className="page">
        <EmptyState title="The data couldn’t be loaded">
          <p className="muted">{state.error}</p>
          <Button variant="default" onClick={() => window.location.reload()}>Try again</Button>
        </EmptyState>
      </main>
    );
  }
  const { bundle } = state;
  return (
    <Layout manifest={bundle.manifest} search={<SearchBox items={buildSearchItems(bundle)} />}>
      <Routes>
        <Route path="/" element={<Overview bundle={bundle} />} />
        {/* Country and region pages became selections on the overview; old links still land there. */}
        <Route path="/countries" element={<Navigate to="/" replace />} />
        <Route path="/country/:iso3" element={<SelectionRedirect bundle={bundle} kind="country" />} />
        <Route path="/region/:code" element={<SelectionRedirect bundle={bundle} kind="region" />} />
        <Route path="/languages" element={<LanguagesDirectory bundle={bundle} />} />
        <Route path="/language/:key" element={<LanguageProfile bundle={bundle} />} />
        <Route path="/methodology" element={<Methodology bundle={bundle} />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Layout>
  );
}
