import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../api/client.ts";
import { useSubmit } from "../api/useSubmit.ts";
import { announce } from "../app/announce.ts";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { FileButton, FileDrop } from "./FileDrop.tsx";
import { readFile, refusalOf, type ReadFile, type Refusal } from "./fileImport/file.ts";
import type { Kind } from "./fileImport/plan.ts";
import { Review } from "./fileImport/Review.tsx";
import { Icon } from "./Icon.tsx";
import { ErrorNotice, Notice } from "./Notice.tsx";

type ImportReport = Schemas["ImportReport"];

const { files } = strings;
const RESULT_ID = "import-result";

const KINDS = {
  contacts: { ...strings.contacts, href: "/contacts" },
  products: { ...strings.products, href: "/products" },
} as const;

interface FileImportProps {
  kind: Kind;
  /** For a card inside another page: no steps, no card of its own and fewer rows at once. */
  compact?: boolean;
  /** A file that was read before, so it is not asked for again. */
  given?: ReadFile | null;
  /** After rows were saved. The lists of the app are refreshed already. */
  onImported?: (report: ImportReport, from: ReadFile) => void;
}

/** From an Excel, CSV or PDF file to saved rows. A person sees and can change all of it first. */
export function FileImport({ kind, compact = false, given = null, onImported }: FileImportProps) {
  const client = useQueryClient();
  const [file, setFile] = useState<File | null>(given?.file ?? null);
  const [read, setRead] = useState<ReadFile | null>(given);
  const [saved, setSaved] = useState<ImportReport | null>(null);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const upload = useSubmit({ send: (chosen: File) => readFile(kind, chosen), onSuccess: setRead });

  function choose(chosen: File) {
    if (upload.isBusy) return;
    const refused = refusalOf(chosen);
    setRefusal(refused);
    setRead(null);
    setSaved(null);
    setFile(refused ? null : chosen);
    if (!refused) upload.submit(chosen);
  }

  async function finish(report: ImportReport, from: ReadFile) {
    setSaved(report);
    // The query keys of both lists start with the kind.
    await client.invalidateQueries({ queryKey: [kind] });
    announce(files.done(report.valid_rows), RESULT_ID);
    onImported?.(report, from);
  }

  const { importHint, importRules, viewAll, href } = KINDS[kind];
  const unread = read?.reading.unread_reason;
  return (
    <div className={compact ? "file-import compact" : "file-import"}>
      {!compact && <Steps current={saved ? 2 : read ? 1 : 0} />}
      <div className={compact ? "file-import-body" : "card"}>
        {refusal && <Notice tone="danger">{files[refusal]}</Notice>}
        {file ? (
          <div className="setting">
            <div className="file-name">
              <Icon name="file" />
              <strong>{file.name}</strong>
            </div>
            {!saved && !upload.isBusy && (
              <FileButton label={files.replace} look="quiet" onFile={choose} />
            )}
          </div>
        ) : (
          <>
            <FileDrop hint={importHint} compact={compact} onFile={choose} />
            <p className="muted small">{importRules}</p>
          </>
        )}
        {upload.isBusy ? (
          <p className="loading" role="status">
            {files.reading}
          </p>
        ) : (
          <ErrorNotice error={upload.error} />
        )}
        {unread && (
          <Notice tone="danger">
            <p>
              <strong>{files.unread}</strong> {unread}
            </p>
          </Notice>
        )}
        {read && !unread && !saved && (
          <Review
            key={`${read.file.name} ${read.file.lastModified}`}
            kind={kind}
            reading={read.reading}
            compact={compact}
            onSaved={(report) => finish(report, read)}
          />
        )}
        {saved && (
          <>
            <h2 id={RESULT_ID} tabIndex={-1}>
              {files.done(saved.valid_rows)}{" "}
              {read && read.reading.rows.length > saved.valid_rows
                ? files.skipped(read.reading.rows.length - saved.valid_rows)
                : ""}
            </h2>
            <div className="actions">
              {!compact && (
                <Link className="button dark" href={href}>
                  {viewAll}
                </Link>
              )}
              <Button
                onClick={() => {
                  setFile(null);
                  setRead(null);
                  setSaved(null);
                }}
              >
                {files.startAgain}
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Steps({ current }: { current: number }) {
  return (
    <ol className="steps">
      {files.steps.map((step, index) => (
        <li key={step} aria-current={index === current ? "step" : undefined}>
          {index + 1}. {step}
        </li>
      ))}
    </ol>
  );
}
