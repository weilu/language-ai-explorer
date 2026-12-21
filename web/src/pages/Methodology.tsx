import { Table } from "@mantine/core";
import { Link } from "react-router";

import { QA_ISSUE_TEXT, formatCount } from "../data/format";
import type { Bundle } from "../data/types";

export function Methodology({ bundle }: { bundle: Bundle }) {
  const { manifest, sources, qa, languages } = bundle;
  const qaTotal = qa.reduce((sum, q) => sum + q.count, 0);
  const withheld = Object.keys(manifest.withheld);
  return (
    <>
      <section className="page-intro">
        <h1 tabIndex={-1}>Methodology and sources</h1>
        <p>
          How the explorer’s figures are built, what each source contributes, and what the data can’t tell you. Data
          release {manifest.release_id}, built {manifest.built_at.slice(0, 10)}.
        </p>
      </section>

      <section className="panel prose" aria-labelledby="m-scope">
        <h2 id="m-scope">Which languages are included</h2>
        <p>
          The {formatCount(languages.length)} languages in this release are Glottolog’s language-level entries,
          excluding sign languages, unclassifiable and artificial languages, bookkeeping entries, and languages Glottolog
          records as extinct. Glottolog also supplies language families and the countries each language is associated
          with. An association says where a language is spoken, not how many people speak it there.
        </p>
        <p>
          Countries follow the World Bank’s list of economies and regions. Territories the World Bank counts within
          another economy are mapped to it: Jersey and Guernsey to the Channel Islands, and French Guiana, Guadeloupe,
          Martinique, Réunion and Mayotte to France. Associations with places outside the list, such as Western Sahara,
          the Cook Islands, Niue and Tokelau, are left out and counted in the data-quality report.
        </p>
      </section>

      <section className="panel prose" aria-labelledby="m-tiers">
        <h2 id="m-tiers">Resource levels</h2>
        <p>
          Each language’s level follows the BYOL thresholds applied to FineWeb2 word counts: extreme-low up to 5 million
          words, low up to 2 billion, mid up to 100 billion, and high above that. English comes from BYOL, because
          FineWeb2 excludes it. “No measurement” means FineWeb2 has no data for the language; it is never treated as very
          low. Low-resource shares use measured languages as the denominator.
        </p>
        <p>
          Speaker numbers are global estimates compiled by BYOL; they are not country counts. They are added up only for
          the speaker share headline: speakers of extreme-low or low languages out of speakers of all measured languages,
          leaving out languages without an estimate. People who speak several languages count once for each, so it is
          not a share of people.
          Joshi et al. (2020), NLLB (2022) and Meta’s current parallel-data levels are shown as reference classes on
          language pages; they use different methods and dates and aren’t comparable to the BYOL levels.
        </p>
      </section>

      <section className="panel prose" aria-labelledby="m-pop">
        <h2 id="m-pop">Population whose census language is low-resource</h2>
        <p>
          Country shares come from the UN Demographic Yearbook’s census tables of population by language, using each
          country’s latest census. A share is shown only when the table counts each person once. Tables where people can
          report several languages, that group combinations of languages, that count households, or that cover only one
          population group are excluded, and selecting the country on the overview says why. Census labels are matched to languages through a
          reviewed list of spellings and then by name; labels that could mean several languages stay unmatched and lower
          the reported coverage. Below 80% coverage the share is marked “shown with caution”.
        </p>
      </section>

      <section className="panel prose" aria-labelledby="m-related">
        <h2 id="m-related">Related languages and parallel text</h2>
        <p>
          Related languages come from Glottolog’s family tree and from URIEL+ distances (genetic, syntactic,
          phonological, sound inventory, all typological features, and geography), each shown with how many features the
          comparison rests on. They are candidates for investigation, not validated transfer recommendations. OPUS counts
          are raw sentence pairs with English summed across corpora; corpora overlap, so they are not unique pairs.
        </p>
      </section>

      <section className="panel" aria-labelledby="m-sources">
        <h2 id="m-sources">Sources</h2>
        <Table.ScrollContainer minWidth={480}><Table aria-label="Sources" fz="sm" verticalSpacing="xs">
            <Table.Thead><Table.Tr><Table.Th scope="col">Source</Table.Th><Table.Th scope="col">Licence</Table.Th><Table.Th scope="col">Version</Table.Th><Table.Th scope="col">Citation</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {sources.map((s) => (
                <Table.Tr key={s.source_id}>
                  <Table.Th scope="row"><a href={s.url}>{s.name}</a></Table.Th>
                  <Table.Td>{s.license}</Table.Td>
                  <Table.Td className="small">{s.release_version}{s.retrieved_at ? `, retrieved ${s.retrieved_at.slice(0, 10)}` : ""}</Table.Td>
                  <Table.Td className="small">{s.citation}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table></Table.ScrollContainer>
        <p className="small"><a href="./NOTICE.md">Full attribution notice</a>. Data derived from CC BY-SA 4.0 sources is shared under the same licence.</p>
        {withheld.length > 0 && <p className="small muted">Withheld for licensing reasons: {withheld.join(", ")}.</p>}
      </section>

      <section className="panel" aria-labelledby="m-qa">
        <h2 id="m-qa">Data-quality report</h2>
        <p className="small muted">
          {qaTotal.toLocaleString("en")} data-quality issues were reported during processing: identifiers that couldn’t be
          matched, records excluded from scope, and conflicts resolved by a documented rule. Unmatched items are reported
          here instead of being guessed.
        </p>
        <Table.ScrollContainer minWidth={480}><Table aria-label="Data-quality issues" fz="sm" verticalSpacing="xs">
            <Table.Thead><Table.Tr><Table.Th scope="col">Source</Table.Th><Table.Th scope="col">Issue</Table.Th><Table.Th scope="col">Count</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {[...qa].sort((a, b) => b.count - a.count).map((q) => (
                <Table.Tr key={`${q.source_id}-${q.issue_type}`}><Table.Td>{q.source_id}</Table.Td><Table.Td>{QA_ISSUE_TEXT[q.issue_type] ?? q.issue_type.replace(/_/g, " ")}</Table.Td><Table.Td className="num">{q.count.toLocaleString("en")}</Table.Td></Table.Tr>
              ))}
            </Table.Tbody>
          </Table></Table.ScrollContainer>
      </section>
      <p className="small"><Link to="/">Back to the overview</Link></p>
    </>
  );
}
