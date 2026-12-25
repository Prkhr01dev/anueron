import { useState } from "react";
import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";

interface FileDropProps {
  /** Which columns the file needs, in words. */
  hint: string;
  onFile: (file: File) => void;
}

/** Drop a CSV file, or press the button and choose one. */
export function FileDrop({ hint, onFile }: FileDropProps) {
  const [isOver, setIsOver] = useState(false);
  return (
    <div
      className={isOver ? "drop over" : "drop"}
      onDragOver={(event) => {
        event.preventDefault();
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsOver(false);
        const file = event.dataTransfer.files[0];
        if (file) onFile(file);
      }}
    >
      <Icon name="upload" />
      <h2>{strings.csv.drop}</h2>
      <p className="muted small">{hint}</p>
      <FileButton label={strings.csv.choose} look="dark" onFile={onFile} />
    </div>
  );
}

interface FileButtonProps {
  label: string;
  look: "dark" | "quiet";
  onFile: (file: File) => void;
}

export function FileButton({ label, look, onFile }: FileButtonProps) {
  return (
    <label className={`button ${look} file-button`}>
      {label}
      <input
        type="file"
        className="visually-hidden"
        accept=".csv,text/csv"
        onChange={({ currentTarget }) => {
          const file = currentTarget.files?.[0];
          // So that choosing the same file again, once it is fixed, still counts as a change.
          currentTarget.value = "";
          if (file) onFile(file);
        }}
      />
    </label>
  );
}
