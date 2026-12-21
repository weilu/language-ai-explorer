import { Box, Text, VisuallyHidden } from "@mantine/core";
import { useElementSize } from "@mantine/hooks";

import { isMeasured } from "../data/aggregate";
import { TIER_LABEL, formatShare } from "../data/format";
import type { Language, Tier } from "../data/types";

const LEVELS: Tier[] = ["very_low", "low", "medium", "high"];
const UNMEASURED = "#c9d0d4";
const MEASURED = "#3d6178";
const BAR = 36;
const CONNECTOR = 56;
const RIBBON = 84;
// Rough width of one label character at 13px, to decide whether a label fits inside its segment.
const CHAR_PX = 7.2;

interface Part { key: string; value: number; fill: string; label: string; short: string; ink: string }
interface Segment extends Omit<Part, "value"> { x: number; w: number }

function layout(parts: Part[], x0: number, width: number): Segment[] {
  const total = parts.reduce((t, p) => t + p.value, 0);
  let x = x0;
  return parts.map((p) => {
    const w = total ? (width * p.value) / total : 0;
    const segment = { key: p.key, x, w, fill: p.fill, label: p.label, short: p.short, ink: p.ink };
    x += w;
    return segment;
  });
}

const fits = (text: string, w: number) => text.length * CHAR_PX + 16 < w;
const fitting = (s: Segment) => (fits(s.label, s.w) ? s.label : fits(s.short, s.w) ? s.short : null);

function Bar({ y, segments }: { y: number; segments: Segment[] }) {
  return (
    <g>
      {segments.map((s) => (
        <g key={s.key}>
          <rect x={s.x} y={y} width={Math.max(s.w - 1, 0)} height={BAR} fill={s.fill} />
          {fitting(s) && (
            <text x={s.x + 8} y={y + BAR / 2} dominantBaseline="central" fontSize={13} fontWeight={600} fill={s.ink}>{fitting(s)}</text>
          )}
        </g>
      ))}
    </g>
  );
}

function Caption({ y, lines, width }: { y: number; lines: string[]; width: number }) {
  return (
    <text x={width - 12} y={y + BAR / 2 - (lines.length - 1) * 8} textAnchor="end" fontSize={13} fill="var(--ink)">
      {lines.map((line, i) => <tspan key={line} x={width - 12} dy={i ? 16 : 0} fontWeight={i ? 400 : 650}>{line}</tspan>)}
    </text>
  );
}

// Three stacked bars joined by ribbons: all languages split by measurement,
// measured languages by level, then speaker estimates by level. The middle
// bar re-scales to the measured languages, and the last re-weights each level
// by speakers, so the ribbons show which levels hold most languages but few speakers.
export function Flow({ languages }: { languages: Language[] }) {
  const { ref, width } = useElementSize();
  const measured = languages.filter(isMeasured);
  const totalSpeakers = measured.reduce((t, l) => t + l.speakers!, 0);
  const levels = LEVELS.map((tier) => {
    const inTier = measured.filter((l) => l.tier === tier);
    return { tier, languages: inTier.length, speakers: inTier.reduce((t, l) => t + l.speakers!, 0) };
  });
  const share = (n: number, whole: number) => formatShare(whole ? n / whole : 0);
  // Dark ink on all but the darkest tier: white on the extreme-low colour falls below 4.5:1.
  const ink = (tier: Tier) => (tier === "high" ? "white" : "var(--ink)");

  const labelW = width < 600 ? 110 : 190;
  const x0 = labelW;
  const barW = Math.max(width - labelW, 0);
  const y1 = 8;
  const y2 = y1 + BAR + CONNECTOR;
  const y3 = y2 + BAR + RIBBON;
  const height = y3 + BAR + 8;

  const top = layout([
    { key: "measured", value: measured.length, fill: MEASURED, ink: "white", label: `${measured.length.toLocaleString("en")} measured (${share(measured.length, languages.length)})`,
      short: measured.length.toLocaleString("en") },
    { key: "unmeasured", value: languages.length - measured.length, fill: UNMEASURED, ink: "var(--ink)", label: `${(languages.length - measured.length).toLocaleString("en")} not measured`,
      short: (languages.length - measured.length).toLocaleString("en") },
  ], x0, barW);
  const middle = layout(levels.map((l) => ({
    key: l.tier, value: l.languages, fill: `var(--tier-${l.tier})`, ink: ink(l.tier),
    label: `${l.languages.toLocaleString("en")} ${TIER_LABEL[l.tier].toLowerCase()} (${share(l.languages, measured.length)})`,
    short: l.languages.toLocaleString("en"),
  })), x0, barW);
  const bottom = layout(levels.map((l) => ({
    key: l.tier, value: l.speakers, fill: `var(--tier-${l.tier})`, ink: ink(l.tier),
    label: `${TIER_LABEL[l.tier]} ${share(l.speakers, totalSpeakers)}`,
    short: share(l.speakers, totalSpeakers),
  })), x0, barW);
  const ym = (a: number, b: number) => (a + b) / 2;

  return (
    <Box ref={ref}>
      {width > 0 && measured.length > 0 && (
        <svg width={width} height={height} aria-hidden="true" style={{ display: "block" }}>
          <Caption y={y1} width={labelW} lines={[`${languages.length.toLocaleString("en")} languages`, "living, in Glottolog"]} />
          <Caption y={y2} width={labelW} lines={["Measured languages", "by resource level"]} />
          <Caption y={y3} width={labelW} lines={["Speaker estimates", "by resource level"]} />
          <path fill={MEASURED} opacity={0.15} d={`M${top[0]!.x},${y1 + BAR} L${top[0]!.x + top[0]!.w},${y1 + BAR}
            C${top[0]!.x + top[0]!.w},${ym(y1 + BAR, y2)} ${x0 + barW},${ym(y1 + BAR, y2)} ${x0 + barW},${y2}
            L${x0},${y2} C${x0},${ym(y1 + BAR, y2)} ${top[0]!.x},${ym(y1 + BAR, y2)} ${top[0]!.x},${y1 + BAR} Z`} />
          {middle.map((m, i) => {
            const b = bottom[i]!;
            const [ya, yb] = [y2 + BAR, y3];
            const mid = ym(ya, yb);
            return (
              <path key={m.key} fill={m.fill} opacity={0.3} d={`M${m.x},${ya} L${m.x + m.w},${ya}
                C${m.x + m.w},${mid} ${b.x + b.w},${mid} ${b.x + b.w},${yb} L${b.x},${yb}
                C${b.x},${mid} ${m.x},${mid} ${m.x},${ya} Z`} />
            );
          })}
          <Bar y={y1} segments={top} />
          <Bar y={y2} segments={middle} />
          <Bar y={y3} segments={bottom} />
        </svg>
      )}
      {measured.length === 0 && <Text c="dimmed">No languages in this selection have both a web-text count and a speaker estimate.</Text>}
      {measured.length > 0 && (
        <Text size="sm" c="dimmed" mt="xs">
          Speaker estimates are BYOL’s global figures and count people once for each language they speak, so they are not
          shares of population; for a region or country, each language’s worldwide estimate is used.
        </Text>
      )}
      <VisuallyHidden>
        <table aria-label="Languages by measurement and level">
          <thead><tr><th scope="col">Group</th><th scope="col">Languages</th><th scope="col">Share of speaker estimates</th></tr></thead>
          <tbody>
            <tr><th scope="row">Living languages</th><td>{languages.length.toLocaleString("en")}</td><td /></tr>
            <tr><th scope="row">Measured</th><td>{measured.length.toLocaleString("en")} ({share(measured.length, languages.length)})</td><td /></tr>
            <tr><th scope="row">Not measured</th><td>{(languages.length - measured.length).toLocaleString("en")}</td><td /></tr>
            {levels.map((l) => (
              <tr key={l.tier}>
                <th scope="row">{TIER_LABEL[l.tier]}</th>
                <td>{l.languages.toLocaleString("en")} ({share(l.languages, measured.length)})</td>
                <td>{share(l.speakers, totalSpeakers)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </VisuallyHidden>
    </Box>
  );
}
