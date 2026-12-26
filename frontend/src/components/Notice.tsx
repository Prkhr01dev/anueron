import type { ReactNode } from "react";
import { ApiError } from "../api/errors.ts";
import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";

interface NoticeProps {
  tone?: "info" | "attention" | "danger";
  children: ReactNode;
}

export function Notice({ tone = "info", children }: NoticeProps) {
  return (
    <div className={`notice ${tone}`} role={tone === "danger" ? "alert" : "status"}>
      <Icon name={tone === "info" ? "info" : "warning"} />
      <div>{children}</div>
    </div>
  );
}

/** Nothing when there is no error, so a form can always include it. */
export function ErrorNotice({ error }: { error: Error | null }) {
  if (!error) return null;
  const known = error instanceof ApiError ? error : null;
  return (
    <Notice tone="danger">
      <p>{known?.message ?? strings.errors.unexpected}</p>
      {known?.requestId && known.status >= 500 && (
        <p className="muted">{strings.errors.reference(known.requestId)}</p>
      )}
    </Notice>
  );
}
