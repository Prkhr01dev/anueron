import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";

interface PickButtonProps {
  isPicking: boolean;
  onToggle: () => void;
}

/** Phones have no room for checkboxes all the time. This shows and hides them. */
export function PickButton({ isPicking, onToggle }: PickButtonProps) {
  return (
    <div className="phone-only">
      <Button aria-pressed={isPicking} onClick={onToggle}>
        {isPicking ? strings.table.stopPicking : strings.table.pick}
      </Button>
    </div>
  );
}
