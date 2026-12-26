import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import type { Selection } from "../../components/DataTable.tsx";
import { FiltersInUse, SearchBox } from "../../components/Toolbar.tsx";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import type { useFilters } from "./useFilters.ts";

const { approvals, playbooks } = strings;

export const SEARCH_ID = "search-requests";

interface ListToolsProps {
  asked: ReturnType<typeof useFilters>;
  selectable: readonly Schemas["ProposalSummary"][];
  selection: Selection;
}

export function ListTools({ asked, selectable, selection: { ids, onChange } }: ListToolsProps) {
  const { q, setQ, playbook, setPlaybook, linkedFilters } = asked;
  const { data: known = [] } = useQuery(playbooksQuery);
  const isAll = selectable.length > 0 && selectable.every(({ id }) => ids.has(id));
  return (
    <div className="list-tools">
      <div className="list-tools-row">
        {selectable.length > 0 && (
          <label className="request-check">
            <input
              type="checkbox"
              aria-label={approvals.selectAll}
              checked={isAll}
              ref={(input) => {
                if (input) input.indeterminate = ids.size > 0 && !isAll;
              }}
              onChange={() => onChange(new Set(isAll ? [] : selectable.map(({ id }) => id)))}
            />
          </label>
        )}
        <SearchBox id={SEARCH_ID} label={approvals.search} value={q} onChange={setQ} />
        <div className="choose">
          <select
            aria-label={playbooks.filter}
            className={playbook ? "in-use" : undefined}
            value={playbook}
            onChange={({ target }) => setPlaybook(target.value)}
          >
            <option value="">{approvals.allPlaybooks}</option>
            {known.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      <FiltersInUse filters={linkedFilters} focusId={SEARCH_ID} />
    </div>
  );
}
