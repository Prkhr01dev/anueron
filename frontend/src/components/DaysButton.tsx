import { useEffect, useId, useRef, useState } from "react";
import { useIsPhone } from "../app/useIsPhone.ts";
import { formatDate, formatMonth, todayInIndia, WEEKDAYS } from "../format.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { canPick, dayForKey, monthAfter, monthOf, weeksOf, withinReach } from "./calendar.ts";
import { Icon } from "./Icon.tsx";
import { between, formatDays, lengthOf, MAX_DAYS, type Days } from "./period.ts";

const { calendar, common } = strings;
const FROM_MONDAY = [...WEEKDAYS.slice(1), ...WEEKDAYS.slice(0, 1)];

interface DaysButtonProps {
  /** The days that are shown now. */
  days: Days;
  onChoose: (days: Days) => void;
}

/** Says which days are shown, and opens a calendar under itself. On phones it is a sheet. */
export function DaysButton({ days, onChoose }: DaysButtonProps) {
  const id = useId();
  const popover = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <button type="button" className="button quiet" popoverTarget={id} aria-haspopup="dialog">
        <Icon name="calendar" look="small" />
        {formatDays(days)}
      </button>
      <div
        ref={popover}
        id={id}
        popover="auto"
        role="dialog"
        aria-label={calendar.title}
        className="calendar"
        onToggle={({ newState }) => setIsOpen(newState === "open")}
      >
        {isOpen && (
          <Calendar
            days={days}
            onChoose={(chosen) => {
              popover.current?.hidePopover();
              onChoose(chosen);
            }}
            onClose={() => popover.current?.hidePopover()}
          />
        )}
      </div>
    </>
  );
}

/** Picks a first and a last day, in either order. */
function Calendar({ days, onChoose, onClose }: DaysButtonProps & { onClose: () => void }) {
  const today = todayInIndia();
  const isPhone = useIsPhone();
  const [chosen, setChosen] = useState<Days | null>(days);
  /** The end that was picked first, while the other one is missing. */
  const [start, setStart] = useState<string | null>(null);
  /** Where the keyboard is. */
  const [focused, setFocused] = useState(days.last);
  const [hovered, setHovered] = useState<string | null>(null);
  /** The later of the two months, and the only one on phones. */
  const [month, setMonth] = useState(monthOf(days.last));
  const grids = useRef<HTMLDivElement>(null);
  /** The arrows beside a month's name keep the focus on themselves. */
  const followsKeys = useRef(true);
  useEffect(() => {
    if (!followsKeys.current) return;
    grids.current?.querySelector<HTMLElement>("[tabindex='0']")?.focus();
  }, [focused]);

  const earlier = monthOf(monthAfter(`${month}-01`, -1));
  const months = isPhone ? [month] : [earlier, month];
  const other = hovered ?? focused;
  const shown = start && canPick(other, today, start) ? between(start, other) : chosen;

  function focusOn(day: string): void {
    followsKeys.current = true;
    setHovered(null);
    setFocused(day);
    if (!months.includes(monthOf(day))) setMonth(monthOf(day));
  }

  function turn(by: number): void {
    const target = monthOf(monthAfter(`${month}-01`, by));
    followsKeys.current = false;
    setHovered(null);
    setMonth(target);
    // The keyboard must find a day in what is shown.
    setFocused(withinReach(`${target}-01`, today));
  }

  function pick(day: string): void {
    focusOn(day);
    if (!canPick(day, today, start)) return;
    setChosen(start ? between(start, day) : null);
    setStart(start ? null : day);
  }

  return (
    <>
      <div
        ref={grids}
        className="months"
        onPointerLeave={() => setHovered(null)}
        onKeyDown={(event) => {
          const target = event.target instanceof HTMLElement && event.target.closest("td");
          const day = target ? dayForKey(event.key, focused) : null;
          if (!day) return;
          event.preventDefault();
          focusOn(withinReach(day, today));
        }}
      >
        {months.map((each) => (
          <Month
            key={each}
            month={each}
            onTurn={turn}
            hasPrevious={each === months[0]}
            hasNext={each === month}
            {...{ focused, today, start, shown }}
            onHover={setHovered}
            onPick={pick}
          />
        ))}
      </div>
      <div className="calendar-foot">
        <div>
          <p role="status">
            {start
              ? calendar.pickLast(formatDate(start))
              : chosen
                ? calendar.chosen(formatDays(chosen), lengthOf(chosen))
                : calendar.pickFirst}
          </p>
          <p className="faint small">{calendar.limit(MAX_DAYS)}</p>
        </div>
        <Button onClick={onClose}>{common.cancel}</Button>
        <Button look="dark" disabled={!chosen} onClick={() => chosen && onChoose(chosen)}>
          {calendar.show}
        </Button>
      </div>
    </>
  );
}

interface MonthProps {
  month: string;
  focused: string;
  today: string;
  start: string | null;
  /** What is chosen, or what would be with the day under the pointer or the focus. */
  shown: Days | null;
  hasPrevious: boolean;
  hasNext: boolean;
  onTurn: (months: number) => void;
  onHover: (day: string | null) => void;
  onPick: (day: string) => void;
}

function Month({ month, today, hasPrevious, hasNext, onTurn, ...rest }: MonthProps) {
  return (
    <div className="month">
      <div className="month-top">
        {hasPrevious && (
          <Button look="bare" isIcon aria-label={calendar.previous} onClick={() => onTurn(-1)}>
            <Icon name="left" />
          </Button>
        )}
        <h3 aria-live="polite">{formatMonth(month)}</h3>
        {hasNext && (
          <Button
            look="bare"
            isIcon
            aria-label={calendar.next}
            // Not `disabled`, which would drop the focus of whoever has just pressed it.
            aria-disabled={month >= monthOf(today) || undefined}
            onClick={() => {
              if (month < monthOf(today)) onTurn(1);
            }}
          >
            <Icon name="right" />
          </Button>
        )}
      </div>
      <table role="grid" aria-label={formatMonth(month)} aria-multiselectable="true">
        <thead>
          <tr>
            {FROM_MONDAY.map(({ short, long }) => (
              <th key={long} scope="col" abbr={long}>
                {short}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {weeksOf(month).map((week, index) => (
            <tr key={index}>
              {week.map((day, weekday) =>
                day === null ? (
                  <td key={weekday} />
                ) : (
                  <Day key={day} {...{ day, today, ...rest }} />
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

type DayProps = Pick<MonthProps, "focused" | "today" | "start" | "shown" | "onHover" | "onPick"> & {
  day: string;
};

function Day({ day, focused, today, start, shown, onHover, onPick }: DayProps) {
  return (
    <td
      className={placeOf(day, shown)}
      aria-selected={shown !== null && day >= shown.first && day <= shown.last}
    >
      <button
        type="button"
        tabIndex={day === focused ? 0 : -1}
        aria-label={nameOf(day, shown)}
        aria-current={day === today ? "date" : undefined}
        aria-disabled={!canPick(day, today, start) || undefined}
        onPointerEnter={({ pointerType }) => {
          if (pointerType === "mouse") onHover(day);
        }}
        onClick={() => onPick(day)}
      >
        {Number(day.slice(8))}
      </button>
    </td>
  );
}

function placeOf(day: string, days: Days | null): string | undefined {
  if (!days || day < days.first || day > days.last) return undefined;
  return ["in", day === days.first && "first", day === days.last && "last"]
    .filter(Boolean)
    .join(" ");
}

function nameOf(day: string, days: Days | null): string {
  const name = formatDate(day);
  if (day === days?.first) return `${name}, ${calendar.isFirst}`;
  return day === days?.last ? `${name}, ${calendar.isLast}` : name;
}
