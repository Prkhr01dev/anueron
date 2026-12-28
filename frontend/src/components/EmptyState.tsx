import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon.tsx";

export interface EmptyStateProps {
  /** What it is about, where no heading says so. */
  icon?: IconName;
  title?: string;
  /** What will be here, or why there is nothing. */
  text: string;
  /** The one step that starts it. */
  children?: ReactNode;
}

export function EmptyState({ icon, title, text, children }: EmptyStateProps) {
  return (
    <div className="empty">
      {icon && <Icon name={icon} />}
      {title && <h2>{title}</h2>}
      <p>{text}</p>
      {children}
    </div>
  );
}
