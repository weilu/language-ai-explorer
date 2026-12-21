import { Anchor, Box, Grid, Group, Paper, SimpleGrid, Stack, Text, Title } from "@mantine/core";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { pickTransferExample, populationContrast } from "../data/story";
import { TIER_LABEL, formatApprox } from "../data/format";
import type { Language, Tier } from "../data/types";
import { ScatterChart } from "./ScatterChart";

const BYOL_URL = "https://arxiv.org/abs/2601.10804";

// Text beside a visual; `flip` puts the text on the right. On small screens
// the text always comes first.
export function StoryRow({ id, title, text, flip = false, children }: {
  id: string; title: string; text: ReactNode; flip?: boolean; children: ReactNode;
}) {
  return (
    <section aria-labelledby={id}>
      <Grid gap="xl" align="center">
        <Grid.Col span={{ base: 12, md: 5 }} order={{ base: 1, md: flip ? 2 : 1 }}>
          <Stack gap="sm">
            <Title order={2} id={id}>{title}</Title>
            {text}
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }} order={{ base: 2, md: flip ? 1 : 2 }}>
          <Paper withBorder p="lg" radius="md">{children}</Paper>
        </Grid.Col>
      </Grid>
    </section>
  );
}

export function WhyItMatters({ example, transfer }: { example: ReactNode; transfer: TransferExample }) {
  return (
    <>
      <Text>
        More than <strong>7,000 languages</strong> are spoken worldwide, but fewer than <strong>100</strong> have enough
        digital text to meaningfully shape how today’s AI models are trained. About <strong>90%</strong> of Common Crawl,
        the largest open web archive used to train them, comes from just <strong>20 languages</strong>.
      </Text>
      <Text>
        Where most people live and work in local languages, this puts the benefits of AI behind a{" "}
        <strong>language barrier</strong>: models trained mostly on English perform worse in other languages, cost more
        to use in them, and can distort meaning, in services from education and health to justice.
        {example && <> {example}</>}
      </Text>
      <Text>
        More text alone won’t close the gap. How much effort a language needs to approach English-level performance
        also depends on its <strong>linguistic features</strong>, its <strong>writing system</strong>, and how much it
        can <strong>gain from related languages</strong>. <span data-testid="transfer-example"><TransferSentence example={transfer} /></span>
      </Text>
      <Text size="sm" c="dimmed">
        Source: <Anchor href={BYOL_URL} size="sm" underline="always">Zamir et al., 2026</Anchor> (BYOL), citing Ethnologue and Common Crawl statistics.
      </Text>
    </>
  );
}

type TransferExample = ReturnType<typeof pickTransferExample>;
const LEVEL_NOUN: Record<Tier, string> = {
  very_low: "an extreme-low-resource", low: "a low-resource", medium: "a mid-resource", high: "a high-resource", unknown: "an unmeasured",
};

function TransferSentence({ example }: { example: TransferExample }) {
  if (!example) return <>Language pages list related languages worth investigating as a starting point.</>;
  const { language, relative } = example;
  const page = <Anchor component={Link} to={`/language/${language.key}`} underline="always">{language.name}</Anchor>;
  if (!relative) return <>For example, the page for {page} lists related languages worth investigating as a starting point.</>;
  return (
    <>
      For example, {page}, {LEVEL_NOUN[language.tier]} language, is closely related to{" "}
      <strong>{relative.name}</strong>, {LEVEL_NOUN[relative.tier]} one; its page lists related languages worth investigating.
    </>
  );
}

const LEVEL_KEY: { tier: Tier; range: string; meaning: string }[] = [
  { tier: "very_low", range: "up to 5 million words", meaning: "negligible digital presence" },
  { tier: "low", range: "up to 2 billion", meaning: "limited but usable text" },
  { tier: "medium", range: "up to 100 billion", meaning: "substantial text" },
  { tier: "high", range: "over 100 billion", meaning: "abundant web-scale text" },
];

// BYOL's four levels, worded after its section 2.1.1; also the colour key for the charts.
export function LevelKey() {
  return (
    <Stack gap={6}>
      <Text size="sm">BYOL groups languages into four levels by how much web text they have:</Text>
      <SimpleGrid component="ul" aria-label="Resource levels" cols={{ base: 1, sm: 2, md: 4 }} spacing="sm" m={0} p={0}
        style={{ listStyle: "none" }}>
        {LEVEL_KEY.map((k) => (
          <Group component="li" key={k.tier} gap={8} wrap="nowrap" align="flex-start">
            <Box w={12} h={12} mt={5} bg={`var(--tier-${k.tier})`} style={{ borderRadius: 2, flex: "none" }} aria-hidden="true" />
            <Text size="sm"><strong>{TIER_LABEL[k.tier]}</strong> {k.range}: {k.meaning}</Text>
          </Group>
        ))}
      </SimpleGrid>
    </Stack>
  );
}

export function SpeakersRow({ languages }: { languages: Language[] }) {
  const pair = populationContrast(languages);
  return (
    <StoryRow id="speakers-title" title="Speakers don’t guarantee data" flip text={
      <Text>
        A large population doesn’t mean a language has digital text.
        {pair && (
          <>
            {" "}{pair.scarce.name} has about {formatApprox(pair.scarce.speakers!)} speakers and{" "}
            {formatApprox(pair.scarce.words!)} words of web text; {pair.rich.name}, with about{" "}
            {formatApprox(pair.rich.speakers!)} speakers, has {formatApprox(pair.rich.words!)}.
          </>
        )}
      </Text>
    }>
      <ScatterChart languages={languages} />
    </StoryRow>
  );
}
