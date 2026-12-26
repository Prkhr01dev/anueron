import type { Schemas } from "../../../api/client.ts";
import { PlainText } from "../../../components/PlainText.tsx";
import { humanise } from "../../../format.ts";
import { strings } from "../../../strings/index.ts";

const { home, playbooks } = strings;
const { draft } = home;

interface ScriptProps {
  spec: Schemas["PlaybookSpec-Output"];
  /** The whole opening as it is spoken. The server only gives it for a saved version. */
  spoken?: string | undefined;
}

/** What the agent will say and do, in the order of the call. */
export function Script({ spec, spoken }: ScriptProps) {
  const notice = spoken?.endsWith(spec.opening) ? spoken.slice(0, -spec.opening.length).trim() : "";
  const { actions = [] } = spec;
  return (
    <dl className="script">
      <dt>{draft.saysFirst}</dt>
      <dd>
        {notice && (
          <p className="muted">
            <PlainText text={notice} />
          </p>
        )}
        <p>
          <strong>
            <PlainText text={spec.opening} />
          </strong>
        </p>
        <p className="faint small">{notice ? draft.noticeIsFixed : draft.noticeComesFirst}</p>
      </dd>
      <dt>{draft.asks}</dt>
      <dd>
        <ol>
          {spec.fields.map(({ key, ask }) => (
            <li key={key}>
              <PlainText text={ask} />
            </li>
          ))}
        </ol>
      </dd>
      <dt>{draft.then}</dt>
      <dd>
        {actions.length === 0
          ? draft.noActions
          : actions.map(({ use, approve }) => (
              <p key={use}>{draft.prepares(humanise(use), playbooks.approvers[approve])}</p>
            ))}
      </dd>
      <dt>{draft.handsOver}</dt>
      <dd>
        {spec.hand_over_when.map((reason) => (
          <p key={reason}>
            <PlainText text={reason} />
          </p>
        ))}
      </dd>
    </dl>
  );
}
