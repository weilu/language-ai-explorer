import { Button, Table } from "@mantine/core";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { isMeasured } from "../data/aggregate";
import { logRange, notableLanguages } from "../data/chart";
import { TIERS, TIER_LABEL, UNPLOTTED_TEXT, formatCount } from "../data/format";
import type { Language, Tier, UnplottedReason } from "../data/types";

// Tier boundaries in words (BYOL thresholds), drawn as vertical strata as in BYOL Figure 3.
const BANDS: [Tier, number, number][] = [
  ["very_low", 1, 5e6],
  ["low", 5e6, 2e9],
  ["medium", 2e9, 1e11],
  ["high", 1e11, 1e14],
];
const TIER_COLOUR: Record<Tier, string> = {
  very_low: "#b96c55", low: "#c39544", medium: "#64a4a5", high: "#31816d", unknown: "#a6adb2",
};

function NotPlotted({ languages }: { languages: Language[] }) {
  const byReason = new Map<UnplottedReason, Language[]>();
  for (const l of languages) {
    if (!l.unplotted_reason) continue;
    byReason.set(l.unplotted_reason, [...(byReason.get(l.unplotted_reason) ?? []), l]);
  }
  return (
    <details className="not-plotted" data-testid="not-plotted">
      <summary>{languages.length.toLocaleString("en")} language{languages.length === 1 ? "" : "s"} not plotted</summary>
      {[...byReason.entries()].map(([reason, items]) => (
        <p key={reason} className="small">
          <strong>{items.length.toLocaleString("en")} with {UNPLOTTED_TEXT[reason]}:</strong>{" "}
          {items.slice(0, 40).map((l, i) => (
            <span key={l.key}>{i > 0 && ", "}<Link to={`/language/${l.key}`}>{l.name}</Link></span>
          ))}
          {items.length > 40 && `, and ${items.length - 40} more`}
        </p>
      ))}
    </details>
  );
}

function ChartTable({ languages }: { languages: Language[] }) {
  return (
    <Table.ScrollContainer minWidth={480}><Table aria-label="Chart data" fz="sm" verticalSpacing="xs">
        <Table.Thead><Table.Tr><Table.Th scope="col">Language</Table.Th><Table.Th scope="col">Speakers</Table.Th><Table.Th scope="col">Words</Table.Th><Table.Th scope="col">Level</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>
          {languages.map((l) => (
            <Table.Tr key={l.key}>
              <Table.Th scope="row"><Link to={`/language/${l.key}`}>{l.name}</Link></Table.Th>
              <Table.Td className="num">{formatCount(l.speakers)}</Table.Td>
              <Table.Td className="num">{formatCount(l.words)}</Table.Td>
              <Table.Td>{TIER_LABEL[l.tier]}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table></Table.ScrollContainer>
  );
}

export function ScatterChart({ languages, all }: { languages: Language[]; all: Language[] }) {
  const container = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const [asTable, setAsTable] = useState(false);
  // Memoised so the plot (and its click handler) is rebuilt only when the data changes.
  const plotted = useMemo(() => languages.filter(isMeasured), [languages]);
  const notPlotted = useMemo(() => languages.filter((l) => !l.plottable), [languages]);
  const byKey = useMemo(() => new Map(all.map((l) => [l.key, l])), [all]);
  const notable = useMemo(() => new Set(notableLanguages(plotted, byKey)), [plotted, byKey]);

  useEffect(() => {
    const node = container.current;
    if (!node || asTable || plotted.length === 0) return;
    let cancelled = false;
    let purge: (() => void) | undefined;
    delete node.dataset.ready;
    import("plotly.js-cartesian-dist-min").then(({ default: Plotly }) => {
      if (cancelled) return;
      purge = () => Plotly.purge(node);
      const traces = TIERS.filter((t) => t !== "unknown").map((tier) => {
        const rows = plotted.filter((l) => l.tier === tier);
        return {
          type: "scatter" as const,
          mode: "markers" as const,
          name: TIER_LABEL[tier],
          x: rows.map((l) => l.words),
          y: rows.map((l) => l.speakers),
          customdata: rows.map((l) => l.key),
          text: rows.map((l) => `<b>${l.name}</b><br>${l.family}<br>${TIER_LABEL[l.tier]} · ${formatCount(l.words)} words<br>${formatCount(l.speakers)} speakers (global estimate)`),
          hovertemplate: "%{text}<extra></extra>",
          marker: { color: TIER_COLOUR[tier], size: 8, line: { color: "#ffffff", width: 1 } },
        };
      });
      const shapes = BANDS.flatMap(([tier, x0, x1]) => [
        { type: "rect" as const, xref: "x" as const, x0, x1, yref: "paper" as const, y0: 0, y1: 1,
          fillcolor: TIER_COLOUR[tier], opacity: 0.08, line: { width: 0 }, layer: "below" as const },
        // A solid strip along the axis, like BYOL's colour bar, ties the bands to the levels above.
        { type: "rect" as const, xref: "x" as const, x0, x1, yref: "paper" as const, y0: 0, y1: 0.02,
          fillcolor: TIER_COLOUR[tier], opacity: 0.9, line: { width: 0 }, layer: "below" as const },
      ]);
      const annotations = plotted.filter((l) => notable.has(l.key)).map((l) => ({
        x: Math.log10(l.words!), y: Math.log10(l.speakers!), text: l.name, showarrow: false, yshift: 10,
        font: { size: 11, color: "#1f2d38" },
      }));
      Plotly.react(node, traces, {
        margin: { l: 64, r: 16, t: 8, b: 48 },
        height: 480,
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff",
        font: { family: "system-ui, sans-serif", size: 12, color: "#1f2d38" },
        xaxis: { type: "log", title: { text: "Words of web text (log scale)" }, gridcolor: "#e6ecef", range: logRange(plotted.map((l) => l.words ?? 0)) },
        yaxis: { type: "log", title: { text: "Speakers (global estimate, log scale)" }, gridcolor: "#e6ecef", range: logRange(plotted.map((l) => l.speakers ?? 0)) },
        legend: { orientation: "h", y: -0.18 },
        shapes,
        annotations,
        hoverlabel: { bgcolor: "#19374c", font: { color: "#ffffff" } },
      }, { displaylogo: false, responsive: true, modeBarButtonsToRemove: ["lasso2d", "select2d"] })
        .then(() => {
          // Lets tests (and assistive tooling) know layout and event binding are done.
          if (!cancelled) node.dataset.ready = "true";
        });
      (node as unknown as { on: (e: string, cb: (ev: { points: { customdata: string }[] }) => void) => void })
        .on("plotly_click", (event) => {
          const key = event.points[0]?.customdata;
          if (key) navigate(`/language/${key}`);
        });
    });
    return () => {
      cancelled = true;
      // Purging removes the plot and its plotly_click listener, so handlers never accumulate.
      purge?.();
    };
  }, [plotted, notable, asTable, navigate]);

  return (
    <section className="chart" aria-labelledby="chart-title">
      <div className="panel__head">
        <h2 id="chart-title">Explore languages by web text and speakers</h2>
        <Button variant="default" size="xs" onClick={() => setAsTable((v) => !v)}>
          {asTable ? "View as chart" : "View as table"}
        </Button>
      </div>
      <p className="small muted">
        Each dot is a language. Hover for details; click a dot to open the language’s page.{" "}
        <span data-testid="chart-count">{plotted.length.toLocaleString("en")} of {languages.length.toLocaleString("en")} languages plotted</span>.
      </p>
      {plotted.length === 0 ? null : asTable ? (
        <ChartTable languages={plotted} />
      ) : (
        // "figure", not "img": Plotly adds focusable toolbar buttons inside.
        <div ref={container} className="chart__canvas" role="figure"
          aria-label={`Scatterplot of ${plotted.length} languages: words of web text against speakers, coloured by resource level`} />
      )}
      {notPlotted.length > 0 && <NotPlotted languages={notPlotted} />}
    </section>
  );
}
