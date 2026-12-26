import { useState } from "react";
import { FileImport } from "../../../components/FileImport.tsx";
import { strings } from "../../../strings/index.ts";
import type { CardOf } from "../assistant.ts";
import type { SavedImport } from "../savedImports.ts";
import type { GivenFile } from "../useChat.ts";
import { CardFrame } from "./CardFrame.tsx";

const { upload } = strings.home;

interface UploadCardProps {
  card: CardOf<"upload">;
  /** The file that came with the message, as it was read then. */
  given: GivenFile | null;
  /** Its name, when the page was reloaded since and no longer has the file. */
  lostFile: string | null;
  /** What was saved from it already, also before the page was reloaded. */
  saved: SavedImport | null;
  onSaved: (saved: SavedImport) => void;
}

export function UploadCard({ card, given, lostFile, onSaved, ...props }: UploadCardProps) {
  const [saved, setSaved] = useState(props.saved);
  /** Known until the page is reloaded. */
  const [name, setName] = useState(given?.file.name);
  // The person said what is in the file, so a reply can no longer mix up the lists.
  const kind = given?.kind ?? card.kind;
  return (
    <CardFrame
      icon="file"
      title={given ? upload.titleOf(given.file.name) : card.title}
      done={
        saved && (
          <>
            <strong>{upload.saved[saved.kind](saved.rows)}</strong>{" "}
            {name ? upload.from(name) : upload.savedOnly}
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
            const { rows, errors } = from.reading;
            const now = {
              kind,
              rows: valid_rows,
              leftOut: rows.length + errors.length - valid_rows,
            };
            setSaved(now);
            setName(from.file.name);
            onSaved(now);
          }}
        />
      </div>
    </CardFrame>
  );
}
