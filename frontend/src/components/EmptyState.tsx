import type { ReactNode } from "react";

interface EmptyStateProps {
  title?: string;
  /** What will be here, or why there is nothing. */
  text: string;
  /** The one step that starts it. */
  children?: ReactNode;
}

export function EmptyState({ title, text, children }: EmptyStateProps) {
  return (
    <div className="empty">
      {title && <h2>{title}</h2>}
      <p>{text}</p>
      {children}
    </div>
  );
}
