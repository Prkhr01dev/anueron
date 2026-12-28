import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { changeSearchParams, useSearchParam } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Button } from "../../components/Button.tsx";
import { DaysButton } from "../../components/DaysButton.tsx";
import type { Option } from "../../components/Field.tsx";
import { FilterSheet } from "../../components/FilterSheet.tsx";
import { Icon } from "../../components/Icon.tsx";
import {
  addressOf,
  formatDays,
  periodFrom,
  PRESETS,
  type Days,
  type Preset,
} from "../../components/period.ts";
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

type Chosen = ReturnType<typeof useScope>;

/** What everything below follows. On a phone one button says it, and opens the choices. */
export function ScopeFilters(chosen: Chosen) {
  const { data: known = [] } = useQuery(playbooksQuery);
  const isPhone = useIsPhone();
  const names = known.map(({ id, name }) => ({ value: id, label: name }));
  return isPhone ? (
    <FilterButton {...chosen} playbooks={names} />
  ) : (
    <FilterRow {...chosen} playbooks={names} />
  );
}

type FilterProps = Chosen & { playbooks: readonly Option[] };

const presets = PRESETS.map((value) => ({ value, label: dashboard.presets[value] }));
const directions = [
  { value: "", label: dashboard.allDirections },
  ...Object.entries(calls.directions).map(([value, label]) => ({ value, label })),
];
const chooseDays = (chosen: Preset | Days) => changeSearchParams({ ...addressOf(chosen) });
const choosePlaybook = (value: string) => changeSearchParams({ playbook: value });
const chooseDirection = (value: string) => changeSearchParams({ direction: value });

function FilterRow({
  scope: { days, playbook, direction },
  preset,
  playbooks: names,
}: FilterProps) {
  return (
    <div className="scope">
      <Segmented label={dashboard.period} options={presets} value={preset} onChange={chooseDays} />
      <DaysButton days={days} onChoose={chooseDays} />
      <Choice
        label={playbooks.filter}
        value={playbook ?? ""}
        options={[{ value: "", label: dashboard.allPlaybooks }, ...names]}
        onChange={choosePlaybook}
      />
      <Choice
        label={calls.direction}
        value={direction ?? ""}
        options={directions}
        onChange={chooseDirection}
      />
    </div>
  );
}

function FilterButton(props: FilterProps) {
  const { scope, preset, playbooks: names } = props;
  const [isOpen, setIsOpen] = useState(false);
  const { days, playbook, direction } = scope;
  const shown = [
    preset ? dashboard.presets[preset] : formatDays(days),
    playbook
      ? (names.find(({ value }) => value === playbook)?.label ?? dashboard.onePlaybook)
      : dashboard.everyPlaybook,
    direction && calls.directions[direction].toLowerCase(),
  ];
  return (
    <>
      <Button aria-haspopup="dialog" onClick={() => setIsOpen(true)}>
        <Icon name="filter" look="small" />
        <span className="cut">{shown.filter(Boolean).join(", ")}</span>
      </Button>
      {isOpen && (
        <FilterSheet
          onClose={() => setIsOpen(false)}
          groups={[
            {
              label: dashboard.period,
              options: presets,
              value: preset,
              onChange: (value) => {
                const chosen = PRESETS.find((each) => each === value);
                if (chosen) chooseDays(chosen);
              },
              more: <DaysButton days={days} onChoose={chooseDays} />,
            },
            {
              label: playbooks.filter,
              options: [{ value: "", label: strings.common.all }, ...names],
              value: playbook ?? "",
              onChange: choosePlaybook,
            },
            {
              label: calls.direction,
              options: directions,
              value: direction ?? "",
              onChange: chooseDirection,
            },
          ]}
        />
      )}
    </>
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
