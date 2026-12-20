import { Route, Routes } from "react-router";

import { EmptyState } from "./components/EmptyState";
import { Layout } from "./components/Layout";
import { useBundle } from "./data/load";
import { NotFound } from "./pages/NotFound";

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
          <button className="button" onClick={() => window.location.reload()}>Try again</button>
        </EmptyState>
      </main>
    );
  }
  const { bundle } = state;
  return (
    <Layout manifest={bundle.manifest}>
      <Routes>
        <Route path="/" element={<h1 tabIndex={-1}>Overview</h1>} />
        <Route path="/countries" element={<h1 tabIndex={-1}>Countries and regions</h1>} />
        <Route path="/country/:iso3" element={<h1 tabIndex={-1}>Country</h1>} />
        <Route path="/region/:code" element={<h1 tabIndex={-1}>Region</h1>} />
        <Route path="/languages" element={<h1 tabIndex={-1}>Languages</h1>} />
        <Route path="/language/:key" element={<h1 tabIndex={-1}>Language</h1>} />
        <Route path="/methodology" element={<h1 tabIndex={-1}>Methodology</h1>} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Layout>
  );
}
