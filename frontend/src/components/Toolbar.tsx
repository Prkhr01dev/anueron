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

interface Search {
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

/** A choice from a list, or a date as YYYY-MM-DD. */
export type Filter = FilterBase & ({ options: readonly Option[] } | { type: "date" });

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
            {inUse.length > 0 && <span className="tag info">{inUse.length}</span>}
          </Button>
        )}
        {children}
      </div>
      {inUse.length > 0 && (
        <ul className="toolbar-row" aria-label={table.filtersInUse}>
          {inUse.map((filter) => (
            <li key={filter.key}>
              <button
                type="button"
                className="pill"
                onClick={() => {
                  filter.onChange("");
                  moveFocus(filterButton);
                }}
              >
                <span className="visually-hidden">{table.removeFilter} </span>
                {filter.label}: {shownValue(filter)}
                <Icon name="close" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {isChoosing && <FilterDialog filters={filters} onClose={() => setIsChoosing(false)} />}
    </div>
  );
}

function shownValue(filter: Filter): string {
  if ("type" in filter) return filter.value;
  return filter.options.find(({ value }) => value === filter.value)?.label ?? filter.value;
}

/** Waits for a pause in the typing, so each letter is not a request. */
function SearchBox({ label, value, onChange }: Search) {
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
        type="search"
        value={text}
        placeholder={table.search}
        autoComplete="off"
        enterKeyHint="search"
        onChange={({ target }) => {
          setText(target.value);
          clearTimeout(pause.current);
          pause.current = window.setTimeout(() => onChange(target.value.trim()), TYPING_PAUSE_MS);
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
          "type" in filter ? (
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
