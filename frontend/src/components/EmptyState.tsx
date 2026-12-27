import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon.tsx";
import { Empty, EmptyContent, EmptyHeader, EmptyMedia } from "./ui/Empty.tsx";

export interface EmptyStateProps {
  /** What it is about. With it the state stands in the middle of a page, not in a card. */
  icon?: IconName;
  title?: string;
  /** What will be here, or why there is nothing. */
  text: string;
  /** The one step that starts it. */
  children?: ReactNode;
}

export function EmptyState({ icon, title, text, children }: EmptyStateProps) {
  if (!icon) {
    return (
      <div className="empty">
        {title && <h2>{title}</h2>}
        <p>{text}</p>
        {children}
      </div>
    );
  }
  return (
    <Empty>
      <EmptyHeader>
        <EmptyMedia>
          <Icon name={icon} />
        </EmptyMedia>
        {title && <h2>{title}</h2>}
        <p className={title ? "mt-1.5 text-muted-foreground" : "text-muted-foreground"}>{text}</p>
      </EmptyHeader>
      {children && <EmptyContent>{children}</EmptyContent>}
    </Empty>
  );
}
