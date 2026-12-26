import { moveFocus } from "../app/announce.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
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

/** What can be done with the selected rows, at the foot of their list. */
export function BulkBar({ count, actions, onClear, listId }: BulkBarProps) {
  return (
    <>
      <p className="visually-hidden" role="status">
        {count > 0 && strings.table.selected(count)}
      </p>
      {count > 0 && (
        <div className="bulk" role="group" aria-label={strings.table.selection}>
          <b>{strings.table.selected(count)}</b>
          {actions.map(({ label, icon, look, onSelect }) => (
            <Button key={label} look={look ? "dark" : "quiet"} onClick={onSelect}>
              {icon && <Icon name={icon} />}
              {label}
            </Button>
          ))}
          <Button
            isIcon
            aria-label={strings.table.clearSelection}
            onClick={() => {
              onClear();
              moveFocus(listId);
            }}
          >
            <Icon name="close" />
          </Button>
        </div>
      )}
    </>
  );
}
