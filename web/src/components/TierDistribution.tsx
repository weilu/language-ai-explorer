import type { Summary } from "../data/aggregate";
import { TIERS, TIER_LABEL } from "../data/format";

// "No measurement" would dwarf the measured bars; its count is in the headline figures.
const MEASURED_TIERS = TIERS.filter((t) => t !== "unknown");

export function TierDistribution({ summary }: { summary: Summary }) {
  return (
    <section className="panel" aria-labelledby="distribution-title">
      <h2 id="distribution-title">Languages by resource level</h2>
      <ul className="distribution">
        {MEASURED_TIERS.map((tier) => {
          const n = summary.tierCounts[tier];
          const width = summary.known ? (100 * n) / summary.known : 0;
          return (
            <li key={tier} className="distribution__row">
              <span>{TIER_LABEL[tier]}</span>
              <span className="num">{n.toLocaleString("en")}</span>
              <span className="distribution__bar" aria-hidden="true">
                <span style={{ width: `${width}%`, background: `var(--tier-${tier})` }} />
              </span>
            </li>
          );
        })}
      </ul>
      <p className="small muted">
        Bars show measured languages. Levels follow BYOL thresholds on FineWeb2 word counts: very low up to 5 million words, low up to 2 billion,
        medium up to 100 billion, high above. A large speaker population doesn’t guarantee digital text.
      </p>
    </section>
  );
}
