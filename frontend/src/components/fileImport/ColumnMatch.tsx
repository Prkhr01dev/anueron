import type { Ref } from "react";
import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";
import { SelectField } from "../Field.tsx";
import { Icon } from "../Icon.tsx";
import { Tag } from "../Tag.tsx";
import { fieldsOf, masked, match, type Choices, type FieldName, type Kind } from "./plan.ts";

const { files } = strings;

interface ColumnMatchProps {
  ref: Ref<HTMLDetailsElement>;
  kind: Kind;
  reading: Schemas["FileReading"];
  fields: Choices["fields"];
  /** To begin with. A person can open and close it. */
  isOpen: boolean;
  onChange: (fields: Choices["fields"]) => void;
}

/** Every column of the file with what it was taken for, and an example from it. */
export function ColumnMatch({ ref, kind, reading, fields, isOpen, onChange }: ColumnMatchProps) {
  const { columns, rows } = reading;
  const options = [
    { value: "", label: files.leaveColumn },
    ...fieldsOf(kind).map((field) => ({ value: field, label: files.fields[field] })),
  ];
  const used = fields.filter((field) => field !== null).length;
  return (
    <details ref={ref} className="column-match" open={isOpen}>
      <summary>
        <span className="column-match-title">{files.whatWeRead}</span>
        <span className="muted small">{files.columnsMatched(used, columns.length)}</span>
        <Icon name="down" />
      </summary>
      <p className="muted small">{files.columnsHint}</p>
      <ul className="column-list">
        {columns.map(({ name, field, how }, index) => {
          const example = rows.find(({ cells }) => cells[index])?.cells[index];
          // Once a person changed it, how it was found no longer matters.
          const found = how && field === fields[index] ? how : null;
          return (
            <li key={index}>
              <SelectField
                label={name}
                hint={
                  example
                    ? files.example(masked(kind, fields[index] ?? null, example))
                    : files.noExample
                }
                value={fields[index] ?? ""}
                options={options}
                onChange={(value) =>
                  onChange(match(fields, index, value === "" ? null : (value as FieldName)))
                }
              />
              {found === "model" && <Tag tone="attention" text={files.how.model} />}
              {found && found !== "model" && (
                <span className="muted small">{files.how[found]}</span>
              )}
            </li>
          );
        })}
      </ul>
    </details>
  );
}
