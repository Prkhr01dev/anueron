import { useState } from "react";
import type { Schemas } from "../api/client.ts";
import { useSubmit } from "../api/useSubmit.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Field } from "./Field.tsx";
import { Form } from "./Form.tsx";
import { Notice } from "./Notice.tsx";

type ImportReport = Schemas["ImportReport"];

interface CsvImportProps {
  /** Which columns the file needs, in words. */
  hint: string;
  send: (file: Blob, dryRun: boolean) => Promise<ImportReport>;
  /** After rows were saved: refresh the list. */
  onImported: () => unknown;
}

/** Checks the file first and saves only on a second, separate click. */
export function CsvImport({ hint, send, onImported }: CsvImportProps) {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const canImport = report?.dry_run && report.valid_rows > 0;
  const upload = useSubmit({
    // Windows reports CSV files as Excel ones, and the server accepts only this type.
    send: (file: File) => send(new Blob([file], { type: "text/csv" }), !canImport),
    onSuccess: (result) => {
      setReport(result);
      return result.dry_run ? undefined : onImported();
    },
    onError: () => setReport(null),
  });
  return (
    <Form error={upload.error} onSubmit={() => file && upload.submit(file)}>
      <Field label={strings.csv.file} hint={hint}>
        {(control) => (
          <input
            {...control}
            type="file"
            accept=".csv,text/csv"
            required
            disabled={upload.isBusy}
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setReport(null);
            }}
          />
        )}
      </Field>
      {report && <Report report={report} />}
      {(!report || canImport) && (
        <Button type="submit" look="dark" isBusy={upload.isBusy}>
          {canImport ? strings.csv.import(report.valid_rows) : strings.csv.check}
        </Button>
      )}
    </Form>
  );
}

function Report({ report }: { report: ImportReport }) {
  const { dry_run, valid_rows, errors } = report;
  return (
    <Notice>
      <p>{dry_run ? strings.csv.ready(valid_rows) : strings.csv.done(valid_rows)}</p>
      {errors.length > 0 && (
        <>
          <p>{strings.csv.skipped(errors.length)}</p>
          <ul>
            {errors.map(({ row, reason }, index) => (
              <li key={index}>{strings.csv.rowError(row, reason)}</li>
            ))}
          </ul>
        </>
      )}
    </Notice>
  );
}
