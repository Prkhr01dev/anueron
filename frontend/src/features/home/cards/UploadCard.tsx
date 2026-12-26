import { useState } from "react";
import { FileImport } from "../../../components/FileImport.tsx";
import { strings } from "../../../strings/index.ts";
import type { CardOf } from "../assistant.ts";
import type { GivenFile } from "../useChat.ts";
import { CardFrame } from "./CardFrame.tsx";

const { upload } = strings.home;

interface Saved {
  rows: number;
  leftOut: number;
  name: string;
}

interface UploadCardProps {
  card: CardOf<"upload">;
  /** The file that came with the message, as it was read then. */
  given: GivenFile | null;
  /** Its name, when the page was reloaded since and no longer has the file. */
  lostFile: string | null;
  onSaved: (rows: number) => void;
}

export function UploadCard({ card, given, lostFile, onSaved }: UploadCardProps) {
  const [saved, setSaved] = useState(() => given && savedOf(given, given.saved));
  // The person said what is in the file, so a reply can no longer mix up the lists.
  const kind = given?.kind ?? card.kind;
  return (
    <CardFrame
      icon="file"
      title={given ? upload.titleOf(given.file.name) : card.title}
      done={
        saved && (
          <>
            <strong>{upload.saved[kind](saved.rows)}</strong> {upload.from(saved.name)}
            {saved.leftOut > 0 && upload.leftOut(saved.leftOut)}
          </>
        )
      }
    >
      <div className="tool-import">
        {lostFile && <p className="muted small">{upload.lost(lostFile)}</p>}
        <FileImport
          kind={kind}
          compact
          given={given}
          onImported={({ valid_rows }, from) => {
            setSaved(savedOf(from, valid_rows));
            onSaved(valid_rows);
          }}
        />
      </div>
    </CardFrame>
  );
}

function savedOf(
  { file, reading }: Pick<GivenFile, "file" | "reading">,
  rows: number | null,
): Saved | null {
  if (rows === null) return null;
  return { rows, leftOut: reading.rows.length + reading.errors.length - rows, name: file.name };
}
