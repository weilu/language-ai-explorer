import { Button, Select, Table } from "@mantine/core";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { EmptyState } from "../components/EmptyState";
import { TierBadge } from "../components/TierBadge";
import { useLanguageDetail } from "../data/load";
import { formatCount } from "../data/format";
import type { Bundle, Language, LanguageDetail } from "../data/types";
import { NotFound } from "./NotFound";

const CAPABILITIES = [
  ["Translation to and from English", "Each direction needs its own evaluation."],
  ["Finding information in local-language documents", "Retrieval and answer quality on representative documents."],
  ["Interacting with AI in the language", "Task completion and quality for the intended uses."],
] as const;

const METRIC_LABEL: Record<string, string> = {
  genetic: "Genetic (family tree)", syntactic: "Syntactic features", phonological: "Phonological features",
  inventory: "Sound inventory", featural: "All typological features", geographic: "Geographic distance",
};

const EQUATE_LABEL: Record<string, string> = {
  dictionary_exists: "Dictionary exists", bible_exists: "Bible translation exists", cc_gb: "Common Crawl text (GB)",
  archival_gb: "Archival material (GB)", datasets_n: "Datasets on Hugging Face", wiki_articles_n: "Wikipedia articles",
  opus_gb: "OPUS parallel text (GB)", xeus_gb: "XEUS speech (GB)", wikitongues_gb: "Wikitongues recordings (GB)",
  models_n: "Models on Hugging Face", models_mean_downloads: "Mean model downloads", models_earliest_date: "Earliest model",
  wiki_active_users: "Active Wikipedia editors",
};

function Row({ label, children }: { label: string; children: ReactNode }) {
  return <><dt>{label}</dt><dd>{children}</dd></>;
}

function Related({ detail }: { detail: LanguageDetail }) {
  const metrics = Object.keys(detail.similarity);
  const [metric, setMetric] = useState(metrics.includes("genetic") ? "genetic" : metrics[0]);
  const neighbours = metric ? detail.similarity[metric] ?? [] : [];
  return (
    <section className="panel" aria-labelledby="related-title">
      <h2 id="related-title">Related languages</h2>
      <p className="small muted">
        Shown as candidates for investigation, not validated transfer recommendations. Similarity alone doesn’t show
        that methods or data will transfer.
      </p>
      <h3>Same branch of the family tree (Glottolog)</h3>
      {detail.relatives.length ? (
        <ul className="inline-list">
          {detail.relatives.map((r) => (
            <li key={r.key}><Link to={`/language/${r.key}`}>{r.name}</Link> <span className="small muted">({r.shared_ancestor})</span></li>
          ))}
        </ul>
      ) : <p className="muted">No other language shares a branch with it in this release.</p>}
      {metrics.length > 0 && (
        <>
          <div className="related__head">
            <h3>Most similar by URIEL+ measure</h3>
            <Select size="xs" w={240} label="Similarity measure" allowDeselect={false} value={metric}
              data={metrics.map((m) => ({ value: m, label: METRIC_LABEL[m] ?? m }))} onChange={(m) => m && setMetric(m)} />
          </div>
          <Table.ScrollContainer minWidth={480}><Table aria-label="Most similar languages" fz="sm" verticalSpacing="xs">
            <Table.Thead><Table.Tr><Table.Th scope="col">Language</Table.Th><Table.Th scope="col">Distance (0 = identical)</Table.Th><Table.Th scope="col">Evidence</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {neighbours.map((n) => (
                <Table.Tr key={n.key}>
                  <Table.Th scope="row"><Link to={`/language/${n.key}`}>{n.name}</Link></Table.Th>
                  <Table.Td className="num">{n.distance.toFixed(2)}</Table.Td>
                  <Table.Td className="small muted num">{n.shared_features} of {n.total_features} features shared</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table></Table.ScrollContainer>
        </>
      )}
    </section>
  );
}

function TechnicalDetails({ language, detail }: { language: Language; detail: LanguageDetail }) {
  return (
    <details className="panel" data-testid="technical-details">
      <summary>Technical details</summary>
      <dl className="facts">
        <Row label="FineWeb2 words by script">
          {Object.entries(detail.scripts).length
            ? Object.entries(detail.scripts).map(([script, words]) => `${script}: ${formatCount(words)}`).join("; ")
            : "No FineWeb2 subset"}
        </Row>
        <Row label="BYOL cluster (k-means, reference only)">{detail.byol_cluster ?? "—"}</Row>
        <Row label="Endangerment (Glottolog AES)">{detail.aes_status?.replace(/_/g, " ") ?? "—"}</Row>
        <Row label="Reference classes">
          Joshi et al. 2020 class {language.joshi_class ?? "—"}; NLLB 2022 {language.nllb2022_level ?? "—"}; Meta OMT{" "}
          {language.omt_level?.replace(/^\d_/, "").replace("_", " ") ?? "—"}. Different methods and dates; not comparable to BYOL tiers.
        </Row>
        <Row label="EQUATE AI Resources (0–1)">{language.equate_ai_resources?.toFixed(3) ?? "—"}</Row>
      </dl>
      {detail.equate && (
        <dl className="facts">
          {Object.entries(detail.equate).map(([measure, value]) => (
            <Row key={measure} label={EQUATE_LABEL[measure] ?? measure}>
              {value ?? (detail.equate_missing?.[measure]?.replace(/_/g, " ") ?? "—")}
            </Row>
          ))}
        </dl>
      )}
      <h3>OPUS parallel text with English</h3>
      <p className="small muted">Raw sentence pairs per corpus; corpora overlap, so they aren’t unique pairs.</p>
      {detail.opus_corpora === null ? <p className="muted">Not licensed for publication in this release.</p>
        : detail.opus_corpora.length === 0 ? <p className="muted">No OPUS corpora with English.</p> : (
          <Table.ScrollContainer minWidth={480}><Table aria-label="OPUS corpora" fz="sm" verticalSpacing="xs">
            <Table.Thead><Table.Tr><Table.Th scope="col">Corpus</Table.Th><Table.Th scope="col">Version</Table.Th><Table.Th scope="col">Sentence pairs</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {detail.opus_corpora.map((c) => (
                <Table.Tr key={`${c.corpus}-${c.version}`}><Table.Th scope="row">{c.corpus}</Table.Th><Table.Td>{c.version}</Table.Td><Table.Td className="num">{formatCount(c.alignment_pairs)}</Table.Td></Table.Tr>
              ))}
            </Table.Tbody>
          </Table></Table.ScrollContainer>
        )}
      {detail.census.length > 0 && (
        <>
          <h3>Census counts</h3>
          <ul>{detail.census.map((c) => <li key={`${c.country}-${c.label}`} className="small">{c.country} {c.year}: “{c.label}”, {c.population.toLocaleString("en")} people</li>)}</ul>
        </>
      )}
    </details>
  );
}

export function LanguageProfile({ bundle }: { bundle: Bundle }) {
  const { key } = useParams();
  const language = bundle.languages.find((l) => l.key === key);
  const detail = useLanguageDetail(language?.key);
  if (!language) return <NotFound what="Language" />;
  const countries = bundle.countries.filter((c) => language.countries.includes(c.key));

  return (
    <>
      <nav aria-label="Breadcrumb" className="small"><Link to="/languages">Languages</Link></nav>
      <section className="page-intro">
        <h1 tabIndex={-1}>{language.name}</h1>
        <p>
          {language.family}{language.iso ? `, ISO 639-3 ${language.iso}` : ""}, Glottocode {language.key}
          {detail.status === "ready" && detail.detail.classification_path.length > 1
            ? `. ${detail.detail.classification_path.join(" › ")}` : ""}
        </p>
      </section>
      <section className="figures" aria-label="Key facts">
        <div className="figure">
          <div className="figure__value"><TierBadge tier={language.tier} /></div>
          <div className="figure__label">Resource level</div>
          <p className="figure__note">
            {language.words === null ? "No text-data measurement."
              // FineWeb2 excludes English; the pipeline takes its size from BYOL (FineWeb v1).
              : `${formatCount(language.words)} words of web text (${language.iso === "eng" ? "BYOL, from FineWeb" : "FineWeb2"}).`}
          </p>
        </div>
        <div className="figure">
          <div className="figure__value num">{formatCount(language.speakers)}</div>
          <div className="figure__label">Speakers</div>
          <p className="figure__note">global estimate compiled by BYOL; not a country count</p>
        </div>
        <div className="figure">
          <div className="figure__value num">{countries.length}</div>
          <div className="figure__label">Countries where it’s spoken</div>
          <p className="figure__note">{countries.map((c, i) => <span key={c.key}>{i > 0 && ", "}<Link to={`/?country=${c.key}`}>{c.name}</Link></span>)}</p>
        </div>
      </section>
      <section className="panel" aria-labelledby="capability-title">
        <h2 id="capability-title">What can existing AI do?</h2>
        <ul className="capabilities">
          {CAPABILITIES.map(([title, note]) => (
            <li key={title}><div><h3>{title}</h3><p className="small muted">{note}</p></div><span className="badge">No evaluation evidence in this release</span></li>
          ))}
        </ul>
      </section>
      {detail.status === "loading" && <p role="status" className="muted">Loading details…</p>}
      {detail.status === "error" && (
        <section className="panel">
          <EmptyState title="Details couldn’t be loaded">
            <p className="muted">Check your connection and try again. Data release {bundle.manifest.release_id}.</p>
            <p className="small muted">{detail.error}</p>
            <Button variant="default" onClick={detail.retry}>Try again</Button>
          </EmptyState>
        </section>
      )}
      {detail.status === "ready" && (
        <>
          <Related detail={detail.detail} />
          <TechnicalDetails language={language} detail={detail.detail} />
        </>
      )}
    </>
  );
}
