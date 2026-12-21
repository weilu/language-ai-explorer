import { Box, Divider, Group, Stack, Text } from "@mantine/core";
import type { ReactNode } from "react";

import type { Summary } from "../data/aggregate";
import { POPULATION_STATUS_TEXT, formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
import type { Population } from "../data/types";

interface Stage { label: string; value: number; note: ReactNode; fill: string; ink: string }

// Stages narrow to their share of all languages, with a floor so a tiny
// stage stays visible; bars count languages, notes carry speaker shares.
const MIN_HEIGHT = 0.08;

function Annotation({ stage, align }: { stage: Stage; align: "flex-start" | "flex-end" }) {
  return (
    <Stack role="group" aria-label={stage.label} gap={2} justify={align} px="xs">
      <Text fz={26} fw={650} lh={1.1} c="var(--navy)" className="num">{stage.value.toLocaleString("en")}</Text>
      <Text fw={650}>{stage.label}</Text>
      <Text size="sm" c="dimmed">{stage.note}</Text>
    </Stack>
  );
}

function HorizontalFunnel({ stages, total }: { stages: Stage[]; total: number }) {
  const heights = stages.map((s) => Math.max(total ? s.value / total : 0, MIN_HEIGHT));
  const n = stages.length;
  return (
    <Box style={{ display: "grid", gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))`, gridTemplateRows: "auto 180px auto", rowGap: 12 }}>
      {stages.map((stage, i) => (
        <Box key={stage.label} style={{ gridColumn: i + 1, gridRow: i % 2 === 0 ? 3 : 1, display: "flex" }}>
          <Annotation stage={stage} align={i % 2 === 0 ? "flex-start" : "flex-end"} />
        </Box>
      ))}
      <svg viewBox={`0 0 ${n * 100} 100`} preserveAspectRatio="none" aria-hidden="true"
        style={{ gridColumn: "1 / -1", gridRow: 2, width: "100%", height: "100%" }}>
        {stages.map((stage, i) => {
          const left = heights[i]!;
          const right = heights[i + 1] ?? left;
          const [x0, x1] = [i * 100 + 1.5, (i + 1) * 100 - 1.5];
          return (
            <polygon key={stage.label} fill={stage.fill}
              points={`${x0},${50 - 50 * left} ${x1},${50 - 50 * right} ${x1},${50 + 50 * right} ${x0},${50 + 50 * left}`} />
          );
        })}
      </svg>
      {stages.map((stage, i) => (
        <Text key={stage.label} aria-hidden="true" fz={20} fw={700} c={stage.ink} className="num"
          style={{ gridColumn: i + 1, gridRow: 2, alignSelf: "center", justifySelf: "center" }}>
          {formatShare(total ? stage.value / total : 0)}
        </Text>
      ))}
    </Box>
  );
}

function StackedFunnel({ stages, total }: { stages: Stage[]; total: number }) {
  return (
    <Stack gap="lg">
      {stages.map((stage) => (
        <Group key={stage.label} wrap="nowrap" align="flex-start" gap="md">
          <Box w="35%" miw={80} pt={6} aria-hidden="true">
            <Box h={20} w={`${Math.max(total ? (100 * stage.value) / total : 0, 1)}%`} bg={stage.fill} style={{ borderRadius: 2 }} />
          </Box>
          <Annotation stage={stage} align="flex-start" />
        </Group>
      ))}
    </Stack>
  );
}

export function Funnel({ summary, population }: { summary: Summary; population?: Population | null }) {
  const usable = hasCensusShare(population);
  const share = (n: number) => formatShare(summary.total ? n / summary.total : 0);
  const stages: Stage[] = [
    { label: "Living languages", value: summary.total, note: "In Glottolog for this selection.", fill: "var(--navy)", ink: "white" },
    { label: "Measured", value: summary.measured, fill: "#3d6178", ink: "white",
      note: `${share(summary.measured)} have both a web-text count and a speaker estimate.` },
    { label: "Low-resource", value: summary.measuredLow, fill: "var(--tier-low)", ink: "var(--ink)",
      note: `Under 2 billion words of web text; ${formatShare(summary.speakerShareLow)} of speaker estimates.` },
    { label: "Almost no web text", value: summary.measuredVeryLow, fill: "var(--tier-very_low)", ink: "white",
      note: `Under 5 million words; ${formatShare(summary.speakerShareVeryLow)} of speaker estimates.` },
  ];
  return (
    <Stack gap="lg" component="section" aria-label="From all languages to those with almost no web text">
      <Box visibleFrom="md"><HorizontalFunnel stages={stages} total={summary.total} /></Box>
      <Box hiddenFrom="md"><StackedFunnel stages={stages} total={summary.total} /></Box>
      {usable && (
        <>
          <Divider />
          <Box role="group" aria-label="Population affected">
            <Text fz={26} fw={650} lh={1.1} c="var(--navy)" className="num">{formatShare(population.share_low_or_very_low)}</Text>
            <Text fw={650}>Population affected</Text>
            <Text size="sm" c="dimmed">
              People whose census language is low-resource (census {population.census_year}, {formatShare(population.coverage)} matched).
              {population.status === "partial" && ` ${POPULATION_STATUS_TEXT.partial}`}
              {population.footnotes && ` Census notes: ${population.footnotes}`}
            </Text>
          </Box>
        </>
      )}
    </Stack>
  );
}
