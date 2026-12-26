import { useQuery } from "@tanstack/react-query";
import { changeSearchParams, useSearchParam } from "../../app/router.tsx";
import { DaysButton } from "../../components/DaysButton.tsx";
import type { Option } from "../../components/Field.tsx";
import { addressOf, periodFrom, PRESETS } from "../../components/period.ts";
import { Segmented } from "../../components/Segmented.tsx";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import type { Scope } from "./queries.ts";

const { calls, dashboard, playbooks } = strings;

/** Kept in the address, so a reload, Back and a shared link all show the same numbers. */
export function useScope() {
  const [period] = useSearchParam("period");
  const [from] = useSearchParam("from");
  const [to] = useSearchParam("to");
  const [playbook] = useSearchParam("playbook");
  const [direction] = useSearchParam("direction");
  const { preset, days } = periodFrom({ period, from, to });
  const scope: Scope = {
    days,
    playbook: playbook || null,
    direction: knownKey(calls.directions, direction),
  };
  return { scope, preset };
}

/** One row that everything below it follows. */
export function ScopeFilters({ scope, preset }: ReturnType<typeof useScope>) {
  const { data: known = [] } = useQuery(playbooksQuery);
  const { days, playbook, direction } = scope;
  return (
    <div className="scope">
      <Segmented
        label={dashboard.period}
        options={PRESETS.map((value) => ({ value, label: dashboard.presets[value] }))}
        value={preset}
        onChange={(chosen) => changeSearchParams({ ...addressOf(chosen) })}
      />
      <DaysButton days={days} onChoose={(chosen) => changeSearchParams({ ...addressOf(chosen) })} />
      <Choice
        label={playbooks.filter}
        value={playbook ?? ""}
        options={[
          { value: "", label: dashboard.allPlaybooks },
          ...known.map(({ id, name }) => ({ value: id, label: name })),
        ]}
        onChange={(value) => changeSearchParams({ playbook: value })}
      />
      <Choice
        label={calls.direction}
        value={direction ?? ""}
        options={[
          { value: "", label: dashboard.allDirections },
          ...Object.entries(calls.directions).map(([value, label]) => ({ value, label })),
        ]}
        onChange={(value) => changeSearchParams({ direction: value })}
      />
    </div>
  );
}

interface ChoiceProps {
  label: string;
  value: string;
  options: readonly Option[];
  onChange: (value: string) => void;
}

/** The first option says what it chooses from, so the label is only for screen readers. */
function Choice({ label, value, options, onChange }: ChoiceProps) {
  return (
    <div className="field">
      <select
        aria-label={label}
        value={value}
        className={value ? "in-use" : undefined}
        onChange={({ target }) => onChange(target.value)}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
