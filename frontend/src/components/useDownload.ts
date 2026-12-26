import { download, type ExportPath, type ExportQuery } from "../api/download.ts";
import { useSubmit } from "../api/useSubmit.ts";
import { strings } from "../strings/index.ts";
import { toast } from "./toast.ts";

/** Excel files of one list: everything that matches the filters, or only chosen rows. */
export function useDownload<P extends ExportPath>(path: P) {
  const excel = useSubmit({
    send: (query: ExportQuery<P>) => download(path, query),
    onSuccess: () => toast(strings.table.downloaded),
  });
  return {
    ...excel,
    /** For a row's menu or the bar under the list. */
    actionFor: (rows: readonly { id: string }[]) => ({
      label: strings.table.download,
      icon: "download" as const,
      onSelect: () => excel.submit({ id: rows.map(({ id }) => id) }),
    }),
  };
}
