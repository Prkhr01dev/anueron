import type { ReactNode } from "react";

interface SplitViewProps {
  list: ReactNode;
  detail: ReactNode;
  /** Phones have room for one of the two: the detail when this is true. */
  isDetailOpen: boolean;
}

/** A list with what was chosen from it beside it. */
export function SplitView({ list, detail, isDetailOpen }: SplitViewProps) {
  return (
    <div className={isDetailOpen ? "split-view detail" : "split-view"}>
      <div className="split-list">{list}</div>
      <div className="split-detail">{detail}</div>
    </div>
  );
}
