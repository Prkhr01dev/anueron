import type { Schemas } from "../../api/client.ts";
import { formatRupees } from "../../format.ts";
import { strings } from "../../strings/index.ts";

const { trust } = strings.dashboard;

/** What the business has spent of its limit. The server sends it to owners only. */
export function Costs({ costs }: { costs: Schemas["Costs"] }) {
  const { calls_paise, models_paise, spent_paise, cap_paise } = costs;
  return (
    <section>
      <h3>{trust.costs}</h3>
      <p className="dash-figure">
        {trust.used(formatRupees(spent_paise), formatRupees(cap_paise))}
      </p>
      <p className="muted">
        {trust.capNote}
        {models_paise > 0 &&
          ` ${trust.costParts(formatRupees(calls_paise), formatRupees(models_paise))}`}
      </p>
    </section>
  );
}
