import { Link } from "react-router";

import { formatCount } from "../data/format";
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
          Each language’s level follows the BYOL thresholds applied to FineWeb2 word counts: very low up to 5 million
          words, low up to 2 billion, medium up to 100 billion, and high above that. English comes from BYOL, because
          FineWeb2 excludes it. “No measurement” means FineWeb2 has no data for the language; it is never treated as very
          low. Low-resource shares use measured languages as the denominator.
        </p>
        <p>
          Speaker numbers are global estimates compiled by BYOL; they are not country counts. They are added up only for
          the speaker share headline: speakers of very low or low languages out of speakers of all measured languages,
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
          population group are excluded, and the country page says why. Census labels are matched to languages through a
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
        <div className="table-scroll">
          <table className="data-table" aria-label="Sources">
            <thead><tr><th scope="col">Source</th><th scope="col">Licence</th><th scope="col">Version</th><th scope="col">Citation</th></tr></thead>
            <tbody>
              {sources.map((s) => (
                <tr key={s.source_id}>
                  <th scope="row"><a href={s.url}>{s.name}</a></th>
                  <td>{s.license}</td>
                  <td className="small">{s.release_version}{s.retrieved_at ? `, retrieved ${s.retrieved_at.slice(0, 10)}` : ""}</td>
                  <td className="small">{s.citation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
        <div className="table-scroll">
          <table className="data-table" aria-label="Data-quality issues">
            <thead><tr><th scope="col">Source</th><th scope="col">Issue</th><th scope="col">Count</th></tr></thead>
            <tbody>
              {[...qa].sort((a, b) => b.count - a.count).map((q) => (
                <tr key={`${q.source_id}-${q.issue_type}`}><td>{q.source_id}</td><td>{q.issue_type.replace(/_/g, " ")}</td><td className="num">{q.count.toLocaleString("en")}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <p className="small"><Link to="/">Back to the overview</Link></p>
    </>
  );
}
