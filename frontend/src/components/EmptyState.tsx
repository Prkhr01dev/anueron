import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon.tsx";
import { WaveArt } from "./WaveArt.tsx";

export interface EmptyStateProps {
  /** What it is about, where no heading says so. */
  icon?: IconName;
  title?: string;
  /** What will be here, or why there is nothing. */
  text: string;
  /** The whole page is empty, not a list in it. */
  isPage?: boolean;
  /** The one step that starts it. */
  children?: ReactNode;
}

export function EmptyState({ icon, title, text, isPage = false, children }: EmptyStateProps) {
  return (
    <div className={isPage ? "empty whole" : "empty"}>
      {isPage && <WaveArt />}
      {icon && !isPage && <Icon name={icon} />}
      {title && <h2>{title}</h2>}
      <p>{text}</p>
      {children}
    </div>
  );
}
