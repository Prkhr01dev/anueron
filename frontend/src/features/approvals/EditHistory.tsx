import type { Schemas } from "../../api/client.ts";
import { JsonView } from "../../components/JsonView.tsx";
import { formatDateTime } from "../../format.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";

const { approvals } = strings;

export function EditHistory({ edits }: { edits: Schemas["EditDetail"][] }) {
  return (
    <ol className="rows">
      {edits.map(({ from_version, before, after, edited_by, created_at }) => (
        <li key={from_version}>
          <h3>{approvals.edited(from_version, from_version + 1)}</h3>
          <p className="muted">{approvals.by(edited_by, formatDateTime(created_at))}</p>
          <div className="columns">
            <div>
              <h4>{approvals.before}</h4>
              <JsonView value={before as Json} />
            </div>
            <div>
              <h4>{approvals.after}</h4>
              <JsonView value={after as Json} />
            </div>
          </div>
        </li>
      ))}
    </ol>
  );
}
