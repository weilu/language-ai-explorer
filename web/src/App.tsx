import { Button } from "@mantine/core";
import { Route, Routes } from "react-router";

import { EmptyState } from "./components/EmptyState";
import { Layout } from "./components/Layout";
import { SearchBox } from "./components/SearchBox";
import { useBundle } from "./data/load";
import { buildSearchItems } from "./data/search";
import { CountriesDirectory, LanguagesDirectory } from "./pages/Directories";
import { CountryPage, RegionPage } from "./pages/Geography";
import { LanguageProfile } from "./pages/LanguageProfile";
import { Methodology } from "./pages/Methodology";
import { NotFound } from "./pages/NotFound";
import { Overview } from "./pages/Overview";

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
        <Route path="/countries" element={<CountriesDirectory bundle={bundle} />} />
        <Route path="/country/:iso3" element={<CountryPage bundle={bundle} />} />
        <Route path="/region/:code" element={<RegionPage bundle={bundle} />} />
        <Route path="/languages" element={<LanguagesDirectory bundle={bundle} />} />
        <Route path="/language/:key" element={<LanguageProfile bundle={bundle} />} />
        <Route path="/methodology" element={<Methodology bundle={bundle} />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Layout>
  );
}
