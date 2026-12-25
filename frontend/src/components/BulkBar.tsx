import { moveFocus } from "../app/announce.ts";
import { strings } from "../strings/index.ts";
import { Icon, type IconName } from "./Icon.tsx";

interface BulkAction {
  label: string;
  icon?: IconName;
  /** The one that stands out. */
  look?: "main";
  onSelect: () => void;
}

interface BulkBarProps {
  count: number;
  actions: readonly BulkAction[];
  onClear: () => void;
  /** Takes the focus once nothing is selected, because the bar has gone. */
  listId: string;
}

/** What can be done with the selected rows. Off the screen while nothing is selected. */
export function BulkBar({ count, actions, onClear, listId }: BulkBarProps) {
  return (
    <div
      className={count > 0 ? "bulk open" : "bulk"}
      role="group"
      aria-label={strings.table.selection}
      inert={count === 0}
    >
      <b role="status">{strings.table.selected(count)}</b>
      <button
        type="button"
        className="bulk-clear"
        onClick={() => {
          onClear();
          moveFocus(listId);
        }}
      >
        <Icon name="close" />
        <span className="visually-hidden">{strings.table.clearSelection}</span>
      </button>
      {actions.map(({ label, icon, look, onSelect }) => (
        <button key={label} type="button" className={look} onClick={onSelect}>
          {icon && <Icon name={icon} />}
          {label}
        </button>
      ))}
    </div>
  );
}
