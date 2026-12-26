import { formatDate } from "../format.ts";
import { dayAfter } from "../json.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Icon } from "./Icon.tsx";
import { useTypedDay } from "./useTypedDay.ts";

const { day } = strings;

interface DayStepperProps {
  /** Such as 2026-12-28. "" until it is known. */
  value: string;
  /** The last day that can hold anything. */
  max?: string | undefined;
  onChange: (day: string) => void;
}

/** One day back or forward. The date itself opens the browser's calendar. */
export function DayStepper({ value, max, onChange }: DayStepperProps) {
  const typed = useTypedDay(value, (chosen) => {
    if (chosen) onChange(chosen);
  });
  return (
    <div className="day-stepper">
      <Button
        isIcon
        aria-label={day.previous}
        disabled={!value}
        onClick={() => onChange(dayAfter(value, -1))}
      >
        <Icon name="left" />
      </Button>
      <span className="day-shown">
        <span aria-hidden="true">{value && formatDate(value)}</span>
        <input
          type="date"
          aria-label={day.choose}
          value={typed.text}
          max={max}
          required
          onClick={({ currentTarget }) => currentTarget.showPicker()}
          onChange={({ target }) => typed.type(target.value)}
          onBlur={typed.reset}
        />
      </span>
      <Button
        isIcon
        aria-label={day.next}
        disabled={!value || (max !== undefined && value >= max)}
        onClick={() => onChange(dayAfter(value, 1))}
      >
        <Icon name="right" />
      </Button>
    </div>
  );
}
