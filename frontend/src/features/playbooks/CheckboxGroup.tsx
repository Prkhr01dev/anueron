interface CheckboxGroupProps<Key extends string> {
  label: string;
  /** Every choice with its name. */
  names: Record<Key, string>;
  chosen: readonly Key[];
  onChange: (chosen: Key[]) => void;
}

/** At least one stays chosen: the last one cannot be cleared. */
export function CheckboxGroup<Key extends string>({
  label,
  names,
  chosen,
  onChange,
}: CheckboxGroupProps<Key>) {
  const keys = Object.keys(names) as Key[];
  return (
    <fieldset>
      <legend>{label}</legend>
      <div className="flex flex-wrap gap-2">
        {keys.map((key) => {
          const isChosen = chosen.includes(key);
          return (
            <label
              key={key}
              className="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-lg border px-3.5 transition-colors duration-150 hover:bg-muted has-checked:border-accent has-checked:bg-selected has-disabled:cursor-default"
            >
              <input
                type="checkbox"
                checked={isChosen}
                disabled={isChosen && chosen.length === 1}
                onChange={() =>
                  onChange(isChosen ? chosen.filter((it) => it !== key) : [...chosen, key])
                }
              />
              {names[key]}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
