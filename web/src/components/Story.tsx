import { Anchor, Grid, Paper, Stack, Text, Title } from "@mantine/core";
import type { ReactNode } from "react";

import { concentration, populationContrast } from "../data/story";
import { formatApprox, formatShare } from "../data/format";
import type { Language } from "../data/types";
import { LevelBars } from "./LevelBars";
import { ScatterChart } from "./ScatterChart";

const BYOL_URL = "https://arxiv.org/abs/2601.10804";

const counted = (n: number, noun: string) => `${n.toLocaleString("en")} ${noun}${n === 1 ? "" : "s"}`;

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

export function WhyItMatters({ example }: { example: ReactNode }) {
  return (
    <>
      <Text>
        More than 7,000 languages are spoken worldwide, but the text AI systems learn from is concentrated in very
        few: about 90% of Common Crawl, the largest open web archive used to train language models, is in twenty
        languages. Models trained on it work less well in other languages, cost more to use in them, and can distort
        meaning, which limits access to AI-enabled services in education, health, justice and the economy.
      </Text>
      {example && <Text>{example}</Text>}
      <Text size="sm" c="dimmed">
        Source: <Anchor href={BYOL_URL} size="sm" underline="always">Zamir et al., 2026</Anchor> (BYOL), citing Ethnologue and Common Crawl statistics.
      </Text>
    </>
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

export function ConcentrationRow({ languages }: { languages: Language[] }) {
  const c = concentration(languages);
  return (
    <StoryRow id="concentration-title" title="Most languages, few speakers" text={
      <Text>
        {c ? (
          <>
            {counted(c.wellResourced, "medium- or high-resource language")} {c.wellResourced === 1 ? "accounts" : "account"} for{" "}
            {formatShare(c.wellResourcedShare)} of speaker estimates; {counted(c.veryLow, "extreme-low-resource language")}{" "}
            {c.veryLow === 1 ? "accounts" : "account"} for {formatShare(c.veryLowShare)}.
          </>
        ) : "No measured languages in this selection."}{" "}
        Speaker estimates count people once per language they speak.
      </Text>
    }>
      <LevelBars languages={languages} />
    </StoryRow>
  );
}
