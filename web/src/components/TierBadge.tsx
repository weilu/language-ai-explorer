import { TIER_LABEL } from "../data/format";
import type { Tier } from "../data/types";

export function TierBadge({ tier }: { tier: Tier }) {
  return (
    <span className="tier">
      <span className="tier__swatch" style={{ background: `var(--tier-${tier})` }} aria-hidden="true" />
      {TIER_LABEL[tier]}
    </span>
  );
}
