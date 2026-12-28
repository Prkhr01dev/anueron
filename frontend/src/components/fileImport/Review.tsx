import { useRef, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { strings } from "../../strings/index.ts";
import { Button } from "../Button.tsx";
import { Icon, type IconName } from "../Icon.tsx";
import { ErrorNotice, Notice } from "../Notice.tsx";
import { cn } from "../ui/cn.ts";
import { InPages } from "../InPages.tsx";
import { ColumnMatch } from "./ColumnMatch.tsx";
import { ConsentForAll } from "./ConsentForAll.tsx";
import { ForAll } from "./ForAll.tsx";
import {
  askedAboutConsent,
  askedForAll,
  asksConsent,
  explain,
  firstChoices,
  isConsentIncomplete,
  maybeConsent,
  missingKey,
  unusedColumns,
  valuesOf,
  type Choices,
  type FieldName,
  type Kind,
} from "./plan.ts";
import { RowsTable, type Source } from "./RowsTable.tsx";
import { sendRows, useCheck } from "./useCheck.ts";

const { files } = strings;

interface ReviewProps {
  kind: Kind;
  reading: Schemas["FileReading"];
  compact: boolean;
  onSaved: (report: Schemas["ImportReport"]) => unknown;
}

/** What was understood, what a person changes about it, and what would be saved. */
export function Review({ kind, reading, compact, onSaved }: ReviewProps) {
  const [choices, setChoices] = useState(() => firstChoices(kind, reading));
  const change = (changes: Partial<Choices>) => setChoices((old) => ({ ...old, ...changes }));
  const columnList = useRef<HTMLDetailsElement>(null);
  const unused = unusedColumns(reading, choices);
  const maybe = maybeConsent(reading, choices);
  const nameOf = (at: number) => reading.columns[at]?.name ?? "";
  const missing = missingKey(kind, choices);
  const rows = reading.rows.map((read) => ({
    row: read.row,
    values: valuesOf(kind, read, choices),
  }));
  const included = rows.filter(({ row }) => !choices.leftOut.has(row));
  const check = useCheck(kind, missing ? [] : included);
  const problems = new Map(
    included.length > 0 && !missing
      ? check.data?.errors.map(({ row, reason }) => [row, explain(reason)])
      : [],
  );
  const ready = included.filter(({ row }) => !problems.has(row));
  const save = useSubmit({
    send: () => sendRows(kind, ready, { dry_run: false }),
    onSuccess: onSaved,
    // Without an answer the rows may be saved. Checking again then shows which ones are.
    onError: () => void check.refetch(),
  });
  return (
    <>
      <ColumnMatch
        ref={columnList}
        kind={kind}
        reading={reading}
        fields={choices.fields}
        isOpen={!compact || missing !== null}
        onChange={(fields) => change({ fields })}
      />
      <Notes notes={reading.notes} />
      {missing ? (
        <Notice>{files.missing[missing]}</Notice>
      ) : (
        <>
          <ForAll
            title={files.sameForAll}
            hint={files.sameForAllHint}
            fields={askedForAll(kind, choices)}
            values={choices.forAll}
            onChange={(forAll) => change({ forAll })}
          />
          <ForAll
            title={files.proof}
            hint={files.proofHint}
            fields={askedAboutConsent(kind, choices)}
            values={choices.forAll}
            onChange={(forAll) => change({ forAll })}
          />
          {asksConsent(kind, choices) && (
            <ConsentForAll
              unused={unused.map(nameOf)}
              maybe={maybe === null ? null : nameOf(maybe)}
              onChooseColumn={() => openColumn(columnList.current, maybe ?? unused[0] ?? 0)}
              consent={choices.consent}
              onChange={(consent) => change({ consent })}
            />
          )}
          <Counts
            compact={compact}
            ready={check.data ? ready.length : null}
            problems={problems.size}
            leftOut={choices.leftOut.size}
          />
          <RowsTable
            kind={kind}
            rows={rows}
            problems={problems}
            sources={sourcesOf(reading, choices.fields)}
            choices={choices}
            compact={compact}
            onChange={change}
          />
        </>
      )}
      <Unread errors={reading.errors} />
      <ErrorNotice error={check.error} />
      <ErrorNotice error={save.error} />
      {!missing && (
        <SaveBar
          count={ready.length}
          isWaiting={!check.isCurrent && included.length > 0 && !check.error}
          isIncomplete={isConsentIncomplete(kind, choices)}
          isSaving={save.isBusy}
          canSave={check.isCurrent || included.length === 0}
          hasProblems={problems.size > 0}
          onCheck={() => void check.refetch()}
          onSave={() => save.submit()}
        />
      )}
    </>
  );
}

/** The list may be closed, and the choice of that column is the next step. */
function openColumn(list: HTMLDetailsElement | null, at: number): void {
  if (!list) return;
  list.open = true;
  list.querySelectorAll("select")[at]?.focus();
}

/** Which column of the file each field comes from, and whether a model only guessed it. */
function sourcesOf(
  { columns }: Schemas["FileReading"],
  fields: Choices["fields"],
): ReadonlyMap<FieldName, Source> {
  const sources = new Map<FieldName, Source>();
  columns.forEach(({ name, field, how }, index) => {
    const chosen = fields[index];
    if (chosen) sources.set(chosen, { name, isGuess: how === "model" && field === chosen });
  });
  return sources;
}

function Notes({ notes }: { notes: readonly string[] }) {
  if (notes.length === 0) return null;
  return (
    <Notice>
      <ul className="stack-tight">
        {notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
    </Notice>
  );
}

interface CountsProps {
  compact: boolean;
  /** Null until the first check. */
  ready: number | null;
  problems: number;
  leftOut: number;
}

function Counts({ compact, ready, problems, leftOut }: CountsProps) {
  if (compact) {
    return (
      <p className="muted small" role="status">
        {ready === null ? files.checking : files.counts(ready, problems, leftOut)}
      </p>
    );
  }
  return (
    <div className="grid grid-cols-3 gap-2.5" role="status">
      <Count icon="verified" name={files.ready} count={ready} />
      <Count
        icon="warning"
        name={files.needsFix}
        count={ready === null ? null : problems}
        isUrgent={problems > 0}
      />
      <Count icon="refused" name={files.leftOut} count={leftOut} />
    </div>
  );
}

interface CountProps {
  icon: IconName;
  name: string;
  count: number | null;
  /** Somebody has to do something about it. */
  isUrgent?: boolean;
}

function Count({ icon, name, count, isUrgent = false }: CountProps) {
  return (
    <p
      className={cn(
        "grid gap-1 rounded-xl border px-4 py-3 max-sm:px-3",
        isUrgent && "border-transparent bg-info text-info-foreground",
      )}
    >
      <span className="font-heading text-3xl leading-none">{count ?? "–"}</span>
      <span className="flex items-center gap-1.5 text-sm font-medium">
        <span className="max-sm:hidden">
          <Icon name={icon} look="small" />
        </span>
        {name}
      </span>
    </p>
  );
}

function Unread({ errors }: { errors: readonly Schemas["RowError"][] }) {
  if (errors.length === 0) return null;
  return (
    <section className="import-problems">
      <h3>{files.unreadRows}</h3>
      <InPages label={files.unreadRows} rows={errors}>
        {(shown) => (
          <table className="simple-table">
            <thead>
              <tr>
                <th>{files.row}</th>
                <th>{files.problem}</th>
              </tr>
            </thead>
            <tbody>
              {shown.map(({ row, reason }, index) => (
                <tr key={index}>
                  <td>{row}</td>
                  <td>{reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </InPages>
    </section>
  );
}

interface SaveBarProps {
  count: number;
  isWaiting: boolean;
  isIncomplete: boolean;
  isSaving: boolean;
  canSave: boolean;
  hasProblems: boolean;
  onCheck: () => void;
  onSave: () => void;
}

/** The one button that saves. In its place, the reason why there is none. */
function SaveBar(props: SaveBarProps) {
  const { count, isWaiting, isIncomplete, isSaving, canSave, hasProblems } = props;
  if (isIncomplete) return <Notice>{files.consentIncomplete}</Notice>;
  if (isWaiting || isSaving) {
    return (
      <div className="actions import-foot">
        <Button look="dark" isBusy>
          {isSaving ? files.import(count) : files.checking}
        </Button>
      </div>
    );
  }
  if (!canSave) {
    return (
      <div className="actions import-foot">
        <Button onClick={props.onCheck}>{files.checkAgain}</Button>
      </div>
    );
  }
  if (count === 0) return <Notice>{files.nothingReady}</Notice>;
  return (
    <div className="actions import-foot">
      <p className="muted small">
        {files.nothingSaved} {hasProblems && files.fixNote}
      </p>
      <Button look="dark" onClick={props.onSave}>
        {files.import(count)}
      </Button>
    </div>
  );
}
