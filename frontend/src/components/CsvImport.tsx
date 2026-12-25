import { useState } from "react";
import type { Schemas } from "../api/client.ts";
import { useSubmit } from "../api/useSubmit.ts";
import { announce } from "../app/announce.ts";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { FileButton, FileDrop } from "./FileDrop.tsx";
import { Icon } from "./Icon.tsx";
import { ErrorNotice, Notice } from "./Notice.tsx";

type ImportReport = Schemas["ImportReport"];

const { csv } = strings;
const RESULT_ID = "import-result";

interface CsvImportProps {
  /** Which columns the file needs, in words. */
  hint: string;
  /** Which rows are left out. */
  rules: string;
  send: (file: Blob, dryRun: boolean) => Promise<ImportReport>;
  /** After rows were saved: refresh the list. */
  onImported: () => unknown;
  /** Where the imported rows are. */
  done: { href: string; label: string };
}

/** Checks a file as soon as it is chosen. Saves only on a second, separate click. */
export function CsvImport({ hint, rules, send, onImported, done }: CsvImportProps) {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [isRefused, setIsRefused] = useState(false);
  const upload = useSubmit({
    // Windows reports CSV files as Excel ones, and the server accepts only this type.
    send: ({ file, dryRun }: { file: File; dryRun: boolean }) =>
      send(new Blob([file], { type: "text/csv" }), dryRun),
    onSuccess: async (result) => {
      setReport(result);
      if (!result.dry_run) await onImported();
      announce(result.dry_run ? csv.nothingSaved : csv.done(result.valid_rows), RESULT_ID);
    },
    // An import without an answer may have saved rows, so the file is checked again first.
    onError: () => setReport(null),
  });
  const isFinished = report?.dry_run === false;

  function choose(chosen: File) {
    if (upload.isBusy) return;
    const isCsv = chosen.name.toLowerCase().endsWith(".csv");
    setIsRefused(!isCsv);
    if (!isCsv) return;
    setFile(chosen);
    setReport(null);
    upload.submit({ file: chosen, dryRun: true });
  }

  return (
    <>
      <Steps current={isFinished ? 2 : file ? 1 : 0} />
      <div className="card">
        {isRefused && <Notice tone="danger">{csv.notCsv}</Notice>}
        <ErrorNotice error={upload.error} />
        {file ? (
          <div className="setting">
            <div className="file-name">
              <Icon name="file" />
              <strong>{file.name}</strong>
            </div>
            {!isFinished && !upload.isBusy && (
              <FileButton label={csv.replace} look="quiet" onFile={choose} />
            )}
          </div>
        ) : (
          <>
            <FileDrop hint={hint} onFile={choose} />
            <p className="muted small">{rules}</p>
          </>
        )}
        {report && <Report report={report} />}
        {file && (
          <div className="actions">
            {isFinished ? (
              <>
                <Link className="button dark" href={done.href}>
                  {done.label}
                </Link>
                <Button
                  onClick={() => {
                    setFile(null);
                    setReport(null);
                  }}
                >
                  {csv.startAgain}
                </Button>
              </>
            ) : (
              <NextButton
                report={report}
                isBusy={upload.isBusy}
                onPress={(dryRun) => upload.submit({ file, dryRun })}
              />
            )}
          </div>
        )}
      </div>
    </>
  );
}

function Steps({ current }: { current: number }) {
  return (
    <ol className="steps">
      {csv.steps.map((step, index) => (
        <li key={step} aria-current={index === current ? "step" : undefined}>
          {index + 1}. {step}
        </li>
      ))}
    </ol>
  );
}

interface NextButtonProps {
  report: ImportReport | null;
  isBusy: boolean;
  onPress: (dryRun: boolean) => void;
}

/** Import what was checked, or check again after a failure. Nothing when no row can be saved. */
function NextButton({ report, isBusy, onPress }: NextButtonProps) {
  if (!report) {
    return (
      <Button look="dark" isBusy={isBusy} onClick={() => onPress(true)}>
        {isBusy ? csv.checking : csv.check}
      </Button>
    );
  }
  if (report.valid_rows === 0) return null;
  return (
    <>
      <Button look="dark" isBusy={isBusy} onClick={() => onPress(false)}>
        {csv.import(report.valid_rows)}
      </Button>
      <span className="muted small">{csv.nothingSaved}</span>
    </>
  );
}

function Report({ report: { dry_run, valid_rows, errors } }: { report: ImportReport }) {
  return (
    <>
      {dry_run ? (
        <div className="import-counts" id={RESULT_ID} tabIndex={-1}>
          <p>
            <span className="figure">{valid_rows}</span> {csv.ready}
          </p>
          <p>
            <span className="figure">{errors.length}</span> {csv.needsFix}
          </p>
        </div>
      ) : (
        <h2 id={RESULT_ID} tabIndex={-1}>
          {csv.done(valid_rows)} {errors.length > 0 && csv.skipped(errors.length)}
        </h2>
      )}
      {errors.length > 0 && (
        <section className="import-problems">
          <h3>{csv.problems}</h3>
          <table className="simple-table">
            <thead>
              <tr>
                <th>{csv.row}</th>
                <th>{csv.problem}</th>
              </tr>
            </thead>
            <tbody>
              {errors.map(({ row, reason }, index) => (
                <tr key={index}>
                  <td>{row}</td>
                  <td>{reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {dry_run && <p className="muted small">{csv.fixNote}</p>}
        </section>
      )}
    </>
  );
}
