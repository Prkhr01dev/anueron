import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { moveFocus } from "../app/announce.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Dialog } from "./Dialog.tsx";
import { TextField, type Option } from "./Field.tsx";
import { Icon } from "./Icon.tsx";
import { useTypedDay } from "./useTypedDay.ts";

const { table } = strings;
const TYPING_PAUSE_MS = 250;
/** As in `app/core/search.py`. */
const LONGEST_SEARCH = 100;

interface Search {
  id?: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
}

interface FilterBase {
  key: string;
  label: string;
  /** "" when it is not in use. */
  value: string;
  onChange: (value: string) => void;
}

/** A choice from a list, or a date as YYYY-MM-DD. A fixed one came with a link: it can only go. */
export type Filter = FilterBase &
  ({ options: readonly Option[] } | { type: "date" } | { type: "fixed"; shown: string });

/** The names of a fixed list as choices. */
export function optionsFrom(names: Record<string, string>): Option[] {
  return Object.entries(names).map(([value, label]) => ({ value, label }));
}

interface ToolbarProps {
  search?: Search;
  filters?: readonly Filter[];
  /** More controls, after the search and the filters. */
  children?: ReactNode;
}

/** What a list shows: a search, filters behind one button, and a pill for each one in use. */
export function Toolbar({ search, filters = [], children }: ToolbarProps) {
  const [isChoosing, setIsChoosing] = useState(false);
  const filterButton = useId();
  const inUse = filters.filter(({ value }) => value !== "");
  return (
    <div className="toolbar">
      <div className="toolbar-row">
        {search && <SearchBox {...search} />}
        {filters.length > 0 && (
          <Button id={filterButton} aria-haspopup="dialog" onClick={() => setIsChoosing(true)}>
            <Icon name="filter" />
            {table.filter}
            {inUse.length > 0 && <span className="muted">{inUse.length}</span>}
          </Button>
        )}
        {children}
      </div>
      <FiltersInUse filters={filters} focusId={filterButton} />
      {isChoosing && <FilterDialog filters={filters} onClose={() => setIsChoosing(false)} />}
    </div>
  );
}

interface FiltersInUseProps {
  filters: readonly Filter[];
  /** Takes the focus from a pill that goes away. */
  focusId: string;
}

export function FiltersInUse({ filters, focusId }: FiltersInUseProps) {
  const inUse = filters.filter(({ value }) => value !== "");
  if (inUse.length === 0) return null;
  return (
    <ul className="toolbar-row" aria-label={table.filtersInUse}>
      {inUse.map((filter) => (
        <li key={filter.key}>
          <button
            type="button"
            className="pill"
            onClick={() => {
              filter.onChange("");
              moveFocus(focusId);
            }}
          >
            <span className="visually-hidden">{table.removeFilter} </span>
            {filter.label}: {shownValue(filter)}
            <Icon name="close" />
          </button>
        </li>
      ))}
    </ul>
  );
}

function shownValue(filter: Filter): string {
  if ("shown" in filter) return filter.shown;
  if ("type" in filter) return filter.value;
  return filter.options.find(({ value }) => value === filter.value)?.label ?? filter.value;
}

/** Waits for a pause in the typing, so each letter is not a request. Escape clears it at once. */
export function SearchBox({ id, label, value, onChange }: Search) {
  const [text, setText] = useState(value);
  const [given, setGiven] = useState(value);
  const pause = useRef(0);
  useEffect(() => () => clearTimeout(pause.current), []);
  // Changed from outside. Without the comparison, a space between two words would be lost.
  if (value !== given) {
    setGiven(value);
    if (value !== text.trim()) setText(value);
  }
  return (
    <label className="search">
      <span className="visually-hidden">{label}</span>
      <Icon name="search" />
      <input
        id={id}
        type="search"
        value={text}
        placeholder={label}
        maxLength={LONGEST_SEARCH}
        autoComplete="off"
        enterKeyHint="search"
        onChange={({ target }) => {
          setText(target.value);
          clearTimeout(pause.current);
          pause.current = window.setTimeout(() => onChange(target.value.trim()), TYPING_PAUSE_MS);
        }}
        onKeyDown={(event) => {
          if (event.key !== "Escape" || !text) return;
          // Around it, the key would also close a drawer.
          event.preventDefault();
          event.stopPropagation();
          clearTimeout(pause.current);
          setText("");
          onChange("");
        }}
      />
    </label>
  );
}

function DayFilter({ label, value, onChange }: FilterBase) {
  const { text, type } = useTypedDay(value, onChange);
  return <TextField type="date" label={label} value={text} onChange={type} />;
}

/** Each choice works at once, and the list behind it follows. */
function FilterDialog({ filters, onClose }: { filters: readonly Filter[]; onClose: () => void }) {
  return (
    <Dialog title={table.filter} onClose={onClose}>
      <div className="stack">
        {filters.map((filter) =>
          "shown" in filter ? null : "type" in filter ? (
            <DayFilter {...filter} key={filter.key} />
          ) : (
            <fieldset key={filter.key}>
              <legend>{filter.label}</legend>
              <div className="picks">
                {[{ value: "", label: strings.common.all }, ...filter.options].map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    className="pick"
                    aria-pressed={option.value === filter.value}
                    onClick={() => filter.onChange(option.value)}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </fieldset>
          ),
        )}
        <div className="actions">
          <Button
            onClick={() => {
              for (const { value, onChange } of filters) if (value) onChange("");
            }}
          >
            {table.clearFilters}
          </Button>
          <Button look="dark" onClick={onClose}>
            {table.showResults}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
