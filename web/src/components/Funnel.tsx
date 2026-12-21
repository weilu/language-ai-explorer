import { Box, Divider, Group, Stack, Text } from "@mantine/core";
import type { ReactNode } from "react";

import type { Summary } from "../data/aggregate";
import { POPULATION_STATUS_TEXT, formatShare } from "../data/format";
import { hasCensusShare } from "../data/population";
import type { Population } from "../data/types";

function Step({ label, value, width, children }: { label: string; value: number; width: number; children: ReactNode }) {
  return (
    <Group role="group" aria-label={label} wrap="nowrap" align="flex-start" gap="md">
      <Box w="40%" miw={96} pt={6} aria-hidden="true">
        <Box h={24} w={`${Math.max(width * 100, 1)}%`} bg="var(--navy)" style={{ borderRadius: 2 }} />
      </Box>
      <Box style={{ flex: 1 }}>
        <Text fz={28} fw={650} lh={1.1} c="var(--navy)" className="num">{value.toLocaleString("en")}</Text>
        <Text fw={650}>{label}</Text>
        <Text size="sm" c="dimmed">{children}</Text>
      </Box>
    </Group>
  );
}

// Bars count languages; the notes carry speaker shares, so each step shows
// both how many languages and how many speakers it covers.
export function Funnel({ summary, population }: { summary: Summary; population?: Population | null }) {
  const width = (n: number) => (summary.total ? n / summary.total : 0);
  const usable = hasCensusShare(population);
  return (
    <Stack gap="lg" component="section" aria-label="From all languages to those with almost no web text">
      <Step label="Living languages" value={summary.total} width={1}>In Glottolog for this selection.</Step>
      <Step label="Measured" value={summary.measured} width={width(summary.measured)}>
        {formatShare(width(summary.measured))} have both a web-text count and a speaker estimate.
      </Step>
      <Step label="Low-resource" value={summary.measuredLow} width={width(summary.measuredLow)}>
        Under 2 billion words of web text; {formatShare(summary.speakerShareLow)} of speaker estimates.
      </Step>
      <Step label="Almost no web text" value={summary.measuredVeryLow} width={width(summary.measuredVeryLow)}>
        Under 5 million words; {formatShare(summary.speakerShareVeryLow)} of speaker estimates.
      </Step>
      {usable && (
        <>
          <Divider />
          <Box role="group" aria-label="Population affected">
            <Text fz={28} fw={650} lh={1.1} c="var(--navy)" className="num">{formatShare(population.share_low_or_very_low)}</Text>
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
