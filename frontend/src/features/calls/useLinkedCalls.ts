import { useSearchParam } from "../../app/router.tsx";
import type { Filter } from "../../components/Toolbar.tsx";
import { WEEKDAYS } from "../../format.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";

const { linked } = strings.calls;

/** What a number on the dashboard or a contact asks this list for, and the pills that take it away again. */
export function useLinkedCalls() {
  const [step, setStep] = useSearchParam("step");
  const [needs, setNeeds] = useSearchParam("needs");
  const [value, setValue] = useSearchParam("value");
  const [recorded, setRecorded] = useSearchParam("recorded");
  const [weekdayText, setWeekday] = useSearchParam("weekday");
  const [hourText, setHour] = useSearchParam("hour");
  const [contact, setContact] = useSearchParam("contact");
  const weekday = numberFrom(weekdayText, 1, 7);
  const hour = numberFrom(hourText, 0, 23);
  const filters = {
    step: knownKey(linked.steps, step),
    needs: knownKey(linked.needs, needs),
    value_status: knownKey(linked.values, value),
    is_recorded: recorded === "yes" ? true : null,
    weekday,
    hour,
    contact: contact || null,
  };
  const pills: Filter[] = [
    // The address holds only an ID, and every row shows the name.
    pill("contact", strings.calls.contact, contact && strings.contacts.onePerson, setContact),
    pill("step", linked.step, filters.step && linked.steps[filters.step], setStep),
    pill("needs", linked.need, filters.needs && linked.needs[filters.needs], setNeeds),
    pill(
      "value",
      linked.value,
      filters.value_status && linked.values[filters.value_status],
      setValue,
    ),
    pill("recorded", linked.recording, filters.is_recorded && linked.recorded, setRecorded),
    // The API counts from Monday, and the list of names from Sunday.
    pill("weekday", linked.weekday, weekday && (WEEKDAYS[weekday % 7]?.long ?? null), setWeekday),
    pill("hour", linked.hour, hour === null ? null : linked.between(hour), setHour),
  ];
  return { filters, pills };
}

function pill(
  key: string,
  label: string,
  shown: string | false | 0 | null,
  onChange: (value: string) => void,
): Filter {
  return { key, label, type: "fixed", value: shown || "", shown: shown || "", onChange };
}

/** Anybody can edit an address. */
function numberFrom(text: string, least: number, most: number): number | null {
  const number = /^\d{1,2}$/.test(text) ? Number(text) : NaN;
  return number >= least && number <= most ? number : null;
}
