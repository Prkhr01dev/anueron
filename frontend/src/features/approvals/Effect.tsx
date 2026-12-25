import type { Schemas } from "../../api/client.ts";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { warningsOf } from "./bulk.ts";

const { approvals } = strings;

interface EffectProps {
  proposal: Schemas["ProposalDetail"];
}

/** What approving would change now, as the server worked it out. */
export function Effects({ proposal: { preview, status } }: EffectProps) {
  if (!preview?.effects.length) {
    return <p>{status === "needs_review" ? approvals.effectUnknown : approvals.noEffect}</p>;
  }
  return (
    <ul>
      {preview.effects.map(({ label, unit, before, after }, index) => (
        <li key={index}>
          {label}: <strong>{approvals.change(before, after, unit)}</strong>
        </li>
      ))}
    </ul>
  );
}

/** What to be careful about before approving. */
export function Warnings({ proposal }: EffectProps) {
  const warnings = warningsOf(proposal);
  if (warnings.length === 0) return null;
  return (
    <Notice tone="danger">
      {warnings.map((warning) => (
        <p key={warning}>{warning}</p>
      ))}
    </Notice>
  );
}
