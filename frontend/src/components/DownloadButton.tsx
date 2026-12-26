import type { ComponentProps } from "react";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Icon } from "./Icon.tsx";

/** Everything that matches the filters in use, as an Excel file. Phones show only the icon. */
export function DownloadButton(props: Pick<ComponentProps<typeof Button>, "isBusy" | "onClick">) {
  return (
    <Button {...props}>
      <Icon name="download" />
      <span className="download-text">{strings.table.download}</span>
    </Button>
  );
}
