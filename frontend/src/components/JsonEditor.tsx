import { useQuery } from "@tanstack/react-query";
import { partsOf, referenceFor, type Reference } from "../app/references.ts";
import { blankOf, isDay, isJsonObject, type Json } from "../json.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { SelectField, TextArea, TextField } from "./Field.tsx";
import { labelOf } from "./JsonView.tsx";
import { QueryView } from "./QueryView.tsx";

const { json } = strings;

interface EditorProps {
  name: string;
  /** From `shapeOf`: decides which control each part gets. */
  shape: Json;
  value: Json;
  onChange: (value: Json) => void;
}

/** A form for any payload. The server knows the real rules and checks what is sent. */
export function JsonEditor({ name, shape, value, onChange }: EditorProps) {
  if (Array.isArray(shape)) {
    return (
      <ListEditor
        name={name}
        shape={shape[0] ?? null}
        items={Array.isArray(value) ? value : []}
        onChange={onChange}
      />
    );
  }
  if (isJsonObject(shape)) {
    const object = isJsonObject(value) ? value : {};
    return partsOf(shape).map(([key, part]) => (
      <JsonEditor
        key={key}
        name={key}
        shape={part}
        value={object[key] ?? null}
        onChange={(next) => onChange({ ...object, [key]: next })}
      />
    ));
  }
  return <ValueEditor name={name} shape={shape} value={value} onChange={onChange} />;
}

interface ListEditorProps {
  name: string;
  shape: Json;
  items: Json[];
  onChange: (items: Json[]) => void;
}

function ListEditor({ name, shape, items, onChange }: ListEditorProps) {
  return (
    <div className="stack">
      <ol className="rows">
        {items.map((item, index) => (
          <li key={index}>
            <fieldset className="stack">
              <legend>{json.item(labelOf(name), index + 1)}</legend>
              <JsonEditor
                name={name}
                shape={shape}
                value={item}
                onChange={(next) => onChange(items.with(index, next))}
              />
              <Button
                aria-label={json.removeItem(index + 1)}
                onClick={() => onChange(items.toSpliced(index, 1))}
              >
                {json.remove}
              </Button>
            </fieldset>
          </li>
        ))}
      </ol>
      {shape !== null && (
        <Button onClick={() => onChange([...items, blankOf(shape)])}>{json.add}</Button>
      )}
    </div>
  );
}

function ValueEditor({ name, shape, value, onChange }: EditorProps) {
  const reference = referenceFor(name);
  if (reference) {
    return <ReferenceEditor reference={reference} value={value} onChange={onChange} />;
  }
  const control = {
    label: labelOf(name),
    value: isJsonObject(value) || Array.isArray(value) ? "" : String(value ?? ""),
  };
  // An example that is missing everywhere may be optional, so it is not demanded.
  const required = shape !== null;
  switch (typeof shape) {
    case "boolean":
      return (
        <SelectField
          {...control}
          required
          options={[CHOOSE, { value: "true", label: json.yes }, { value: "false", label: json.no }]}
          onChange={(text) => onChange(text === "" ? null : text === "true")}
        />
      );
    case "number":
      return (
        <TextField
          {...control}
          type="number"
          step={Number.isInteger(shape) ? 1 : "any"}
          required
          onChange={(text) => onChange(text === "" ? null : Number(text))}
        />
      );
    default: {
      const onText = (text: string) => onChange(text === "" ? null : text);
      return isDay(shape) ? (
        <TextField {...control} type="date" required onChange={onText} />
      ) : (
        <TextArea {...control} required={required} onChange={onText} />
      );
    }
  }
}

const CHOOSE = { value: "", label: json.choose };

interface ReferenceEditorProps {
  reference: Reference;
  value: Json;
  onChange: (value: Json) => void;
}

function ReferenceEditor({ reference, value, onChange }: ReferenceEditorProps) {
  const query = useQuery(reference.query);
  return (
    <QueryView query={query}>
      {(options) => (
        <SelectField
          label={reference.label}
          required
          options={[CHOOSE, ...options]}
          value={options.find((option) => option.value === value)?.value ?? ""}
          onChange={(id) => onChange(id || null)}
        />
      )}
    </QueryView>
  );
}
