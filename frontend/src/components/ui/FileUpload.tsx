import { useRef, useState } from "react";
import { Icon } from "../Icon.tsx";
import { cn } from "./cn.ts";

interface FileUploadProps {
  title: string;
  /** Which files, and how large. */
  hint: string;
  choose: string;
  accept: string;
  onFile: (file: File) => void;
  /** The file that is being read right now. */
  reading?: { name: string; text: string } | undefined;
  isCompact?: boolean;
}

/** A place to drop a file, or to choose one. Its dashed edge runs while the file is read. */
export function FileUpload(props: FileUploadProps) {
  const { title, hint, choose, accept, onFile, reading, isCompact = false } = props;
  const [isOver, setIsOver] = useState(false);
  const depth = useRef(0);
  const isBusy = reading !== undefined;
  const leave = () => {
    depth.current = 0;
    setIsOver(false);
  };
  return (
    <div
      className={cn(
        "group relative flex min-w-0 flex-col items-center justify-center gap-3.5 rounded-2xl bg-muted px-4 text-center",
        "transition-colors duration-200 ease-out",
        isCompact ? "py-6" : "min-h-64 py-10",
        isOver && "bg-selected",
      )}
      aria-busy={isBusy}
      onDragEnter={() => {
        depth.current += 1;
        if (!isBusy) setIsOver(true);
      }}
      onDragOver={(event) => event.preventDefault()}
      onDragLeave={() => {
        depth.current -= 1;
        if (depth.current <= 0) leave();
      }}
      onDrop={(event) => {
        event.preventDefault();
        event.stopPropagation();
        leave();
        const [file] = event.dataTransfer.files;
        if (file && !isBusy) onFile(file);
      }}
    >
      <svg
        className="pointer-events-none absolute inset-0 size-full overflow-visible"
        aria-hidden="true"
      >
        <rect
          x="0.75"
          y="0.75"
          rx="15.25"
          pathLength="240"
          className={cn("upload-edge", isOver && "over", isBusy && "running")}
        />
      </svg>
      <span
        className={cn(
          "flex size-12 items-center justify-center rounded-full border bg-background text-info-foreground shadow-sm/5 transition-transform duration-200 ease-out motion-reduce:transition-none [&_svg]:size-6",
          isOver && "-translate-y-1 scale-105",
        )}
      >
        <Icon name={isBusy ? "file" : "upload"} />
      </span>
      {reading ? (
        <div role="status" className="grid max-w-full gap-0.5">
          <p className="font-heading text-xl wrap-anywhere">{reading.name}</p>
          <p className="text-muted-foreground">{reading.text}</p>
        </div>
      ) : (
        <>
          <div className="grid max-w-md gap-1">
            <p className="font-heading text-xl">{title}</p>
            <p className="text-[0.8125rem] text-muted-foreground">{hint}</p>
          </div>
          <label className="button dark relative cursor-pointer has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring">
            {choose}
            <input
              type="file"
              accept={accept}
              className="visually-hidden"
              onChange={(event) => {
                const [file] = event.target.files ?? [];
                // The same file can be chosen again after it was corrected.
                event.target.value = "";
                if (file) onFile(file);
              }}
            />
          </label>
        </>
      )}
    </div>
  );
}
