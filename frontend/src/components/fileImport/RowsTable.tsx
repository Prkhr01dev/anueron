import { Fragment, useState } from "react";
import { strings } from "../../strings/index.ts";
import { Button } from "../Button.tsx";
import { Dialog } from "../Dialog.tsx";
import { Form } from "../Form.tsx";
import { Icon } from "../Icon.tsx";
import { InPages } from "../InPages.tsx";
import {
  asksConsent,
  editsAfter,
  fieldsOf,
  masked,
  type Choices,
  type FieldName,
  type Kind,
  type Values,
} from "./plan.ts";
import { ValueField } from "./ValueField.tsx";

const { files, table, common } = strings;

interface Row {
  row: number;
  values: Values;
}

/** Where a field comes from. */
export interface Source {
  name: string;
  isGuess: boolean;
}

interface RowsTableProps {
  kind: Kind;
  rows: readonly Row[];
  /** By row number, in words. */
  problems: ReadonlyMap<number, string>;
  sources: ReadonlyMap<FieldName, Source>;
  choices: Choices;
  /** In a chat it starts with fewer rows. */
  compact: boolean;
  onChange: (changes: Pick<Choices, "leftOut"> | Pick<Choices, "edits">) => void;
}

/** What would be saved, row by row. Rows with a problem come first. */
export function RowsTable(props: RowsTableProps) {
  const { kind, rows, problems, sources, choices, compact, onChange } = props;
  const [editing, setEditing] = useState<Row | null>(null);
  const { leftOut, edits } = choices;
  const columns = fieldsOf(kind).filter((field) => rows.some(({ values }) => values[field]));
  const inOrder = [
    ...rows.filter(({ row }) => problems.has(row)),
    ...rows.filter(({ row }) => !problems.has(row)),
  ];
  const isAll = leftOut.size === 0;

  function toggle(row: number) {
    const next = new Set(leftOut);
    if (!next.delete(row)) next.add(row);
    onChange({ leftOut: next });
  }

  return (
    <>
      <InPages label={files.rows} rows={inOrder} className="panel" {...(compact && { size: 10 })}>
        {(shown) => (
          // It scrolls sideways, so the keyboard must be able to reach it.
          <div className="table-scroll" role="region" aria-label={files.rows} tabIndex={0}>
            <table className="import-rows file-table">
              <thead>
                <tr>
                  <th className="cell-check">
                    {/* Unlike a page of records: every row of the file, as the counts above it. */}
                    <label title={files.includeAll}>
                      <input
                        type="checkbox"
                        checked={isAll}
                        ref={(input) => {
                          if (input) input.indeterminate = !isAll && leftOut.size < rows.length;
                        }}
                        onChange={() =>
                          onChange({ leftOut: new Set(isAll ? rows.map(({ row }) => row) : []) })
                        }
                      />
                      <span className="visually-hidden">{files.includeAll}</span>
                    </label>
                  </th>
                  <th>{files.row}</th>
                  {columns.map((field) => (
                    <th key={field}>
                      {files.fields[field]}
                      <Origin source={sources.get(field)} />
                    </th>
                  ))}
                  <th>
                    <span className="visually-hidden">{table.actions}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {shown.map((each) => {
                  const { row, values } = each;
                  const problem = problems.get(row);
                  return (
                    <Fragment key={row}>
                      <tr className={rowLook(leftOut.has(row), problem)}>
                        <td className="cell-check">
                          <label>
                            <input
                              type="checkbox"
                              checked={!leftOut.has(row)}
                              onChange={() => toggle(row)}
                            />
                            <span className="visually-hidden">{files.includeRow(row)}</span>
                          </label>
                        </td>
                        <td>{row}</td>
                        {columns.map((field) => (
                          <td key={field}>{masked(kind, field, values[field] ?? "")}</td>
                        ))}
                        <td>
                          <Button aria-label={files.editRow(row)} onClick={() => setEditing(each)}>
                            {files.edit}
                          </Button>
                        </td>
                      </tr>
                      {problem && (
                        <tr className="bad why">
                          <td />
                          <td colSpan={columns.length + 2}>
                            <span className="why-text">
                              <Icon name="warning" />
                              {problem}
                            </span>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </InPages>
      {editing && (
        <EditRow
          kind={kind}
          row={editing}
          isToCorrect={problems.has(editing.row)}
          // One statement covers everyone here, so a single row cannot add its own.
          withConsent={!asksConsent(kind, choices)}
          onClose={() => setEditing(null)}
          onSave={(values) => {
            const { row, values: shown } = editing;
            onChange({ edits: new Map(edits).set(row, editsAfter(edits.get(row), shown, values)) });
            setEditing(null);
          }}
        />
      )}
    </>
  );
}

function Origin({ source }: { source: Source | undefined }) {
  if (!source) return null;
  return (
    <small className={source.isGuess ? "guess" : undefined}>
      {source.isGuess ? files.fromGuess(source.name) : files.from(source.name)}
    </small>
  );
}

function rowLook(isLeftOut: boolean, problem: string | undefined): string | undefined {
  if (isLeftOut) return "left-out";
  return problem ? "bad" : undefined;
}

interface EditRowProps {
  kind: Kind;
  row: Row;
  /** Only then its phone number is there in full. */
  isToCorrect: boolean;
  withConsent: boolean;
  onSave: (values: Values) => void;
  onClose: () => void;
}

function EditRow({ kind, row, isToCorrect, withConsent, onSave, onClose }: EditRowProps) {
  // As it was when the dialog opened. A check that ends meanwhile changes no field.
  const [hidden] = useState(() => (isToCorrect ? "" : (row.values.phone ?? "")));
  const fields = fieldsOf(kind).filter((field) => withConsent || !field.startsWith("consent_"));
  const [values, setValues] = useState<Values>(() =>
    Object.fromEntries(
      fields.map((field) => [field, field === "phone" && hidden ? "" : (row.values[field] ?? "")]),
    ),
  );
  const save = () => onSave(values.phone ? values : { ...values, phone: hidden });
  return (
    <Dialog title={files.editRow(row.row)} onClose={onClose}>
      <Form error={null} onSubmit={save}>
        <p className="muted small">{files.editHint}</p>
        {fields.map((field) => (
          <ValueField
            key={field}
            field={field}
            value={values[field] ?? ""}
            empty={files.notGiven}
            hint={
              field === "phone" && hidden ? files.keepPhone(masked(kind, field, hidden)) : undefined
            }
            onChange={(value) => setValues({ ...values, [field]: value })}
          />
        ))}
        <div className="actions">
          <Button type="submit" look="dark">
            {files.save}
          </Button>
          <Button onClick={onClose}>{common.cancel}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
