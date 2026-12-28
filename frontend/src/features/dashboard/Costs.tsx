import type { Schemas } from "../../api/client.ts";
import { Meter } from "../../components/ui/Meter.tsx";
import { formatRupees } from "../../format.ts";
import { strings } from "../../strings/index.ts";

const { trust } = strings.dashboard;

/** What the business has spent of its limit. The server sends it to owners only. */
export function Costs({ costs }: { costs: Schemas["Costs"] }) {
  const { calls_paise, models_paise, spent_paise, cap_paise } = costs;
  const spent = formatRupees(spent_paise);
  const cap = formatRupees(cap_paise);
  return (
    <div className="trust-line">
      <span>{trust.costs(cap)}</span>
      <strong>{spent}</strong>
      <Meter
        label={trust.spent}
        value={spent_paise}
        max={cap_paise}
        text={trust.used(spent, cap)}
      />
      {models_paise > 0 && (
        <p className="faint small">
          {trust.costParts(formatRupees(calls_paise), formatRupees(models_paise))}
        </p>
      )}
    </div>
  );
}
