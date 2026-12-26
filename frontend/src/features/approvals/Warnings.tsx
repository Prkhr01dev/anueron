import type { Schemas } from "../../api/client.ts";
import { Notice } from "../../components/Notice.tsx";
import { warningsOf } from "./bulk.ts";

interface WarningsProps {
  proposal: Schemas["ProposalDetail"];
}

/** What to be careful about before approving. */
export function Warnings({ proposal }: WarningsProps) {
  const warnings = warningsOf(proposal);
  if (warnings.length === 0) return null;
  return (
    <Notice tone="attention">
      {warnings.map((warning) => (
        <p key={warning}>{warning}</p>
      ))}
    </Notice>
  );
}
