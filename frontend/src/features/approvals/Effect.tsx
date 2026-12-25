import type { Schemas } from "../../api/client.ts";
import { Facts } from "../../components/Facts.tsx";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";

const { approvals } = strings;

/** What approving would change now, as the server worked it out, and what to be careful about. */
export function Effect({ proposal }: { proposal: Schemas["ProposalDetail"] }) {
  const { preview, status } = proposal;
  const warnings = [...proposal.warnings, ...(preview?.warnings ?? [])];
  const none = status === "needs_review" ? approvals.effectUnknown : approvals.noEffect;
  return (
    <>
      {preview?.effects.length ? (
        <ul className="rows">
          {preview.effects.map(({ label, unit, before, after }, index) => (
            <li key={index}>
              <Facts facts={{ [label]: approvals.change(before, after, unit) }} />
            </li>
          ))}
        </ul>
      ) : (
        <p>{none}</p>
      )}
      {warnings.length > 0 && (
        <Notice tone="danger">
          {warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </Notice>
      )}
    </>
  );
}
