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
      {keys.map((key) => {
        const isChosen = chosen.includes(key);
        return (
          <label key={key} className="checkbox">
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
    </fieldset>
  );
}
