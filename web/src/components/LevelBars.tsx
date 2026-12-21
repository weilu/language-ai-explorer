import { BarChart } from "@mantine/charts";
import { Stack, Table } from "@mantine/core";

import { isMeasured } from "../data/aggregate";
import { TIER_LABEL, formatShare } from "../data/format";
import type { Language, Tier } from "../data/types";
import { TierBadge } from "./TierBadge";

const LEVELS: Tier[] = ["very_low", "low", "medium", "high"];

export function LevelBars({ languages }: { languages: Language[] }) {
  const measured = languages.filter(isMeasured);
  const speakers = measured.reduce((t, l) => t + l.speakers!, 0);
  const rows = LEVELS.map((tier) => {
    const inTier = measured.filter((l) => l.tier === tier);
    return { tier, languages: inTier.length, speakers: inTier.reduce((t, l) => t + l.speakers!, 0) };
  });
  const share = (n: number, whole: number) => (whole ? (100 * n) / whole : 0);
  const data = [
    { group: "Languages", ...Object.fromEntries(rows.map((r) => [r.tier, share(r.languages, measured.length)])) },
    { group: "Speaker estimates", ...Object.fromEntries(rows.map((r) => [r.tier, share(r.speakers, speakers)])) },
  ];
  return (
    <Stack gap="sm">
      {/* The table below carries the same numbers for screen readers and doubles as the legend. */}
      <div aria-hidden="true" inert>
        <BarChart h={160} data={data} dataKey="group" type="percent" orientation="vertical" yAxisProps={{ width: 120 }} withTooltip={false}
          series={LEVELS.map((tier) => ({ name: tier, label: TIER_LABEL[tier], color: `var(--tier-${tier})` }))} />
      </div>
      <Table aria-label="Languages and speaker estimates by resource level" fz="sm" verticalSpacing={4}>
        <Table.Thead>
          <Table.Tr><Table.Th scope="col">Level</Table.Th><Table.Th scope="col">Languages</Table.Th><Table.Th scope="col">Speaker estimates</Table.Th></Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {rows.map((r) => (
            <Table.Tr key={r.tier}>
              <Table.Th scope="row" fw={400}><TierBadge tier={r.tier} /></Table.Th>
              <Table.Td className="num">{r.languages.toLocaleString("en")} ({formatShare(share(r.languages, measured.length) / 100)})</Table.Td>
              <Table.Td className="num">{formatShare(share(r.speakers, speakers) / 100)}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}
