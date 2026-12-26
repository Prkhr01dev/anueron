import type { paths } from "./schema.ts";
import { ApiError, errorFrom, noAnswer } from "./errors.ts";
import { urlOf } from "./client.ts";
import { strings } from "../strings/index.ts";

export type ExportPath = Extract<keyof paths, `${string}/export.xlsx`>;
/** The filters of the list, or only some of its rows. */
export type ExportQuery<P extends ExportPath> =
  NonNullable<paths[P]["get"]["parameters"]["query"]> | { id: string[] };

/** As many as `ChosenRows` in the backend takes. They travel in the address. */
const MOST_CHOSEN = 200;

/** Fetches an Excel file first, so an error shows on the page instead of replacing it. */
export async function download<P extends ExportPath>(
  path: P,
  query: ExportQuery<P>,
): Promise<void> {
  const chosen = "id" in query ? (query.id?.length ?? 0) : 0;
  if (chosen > MOST_CHOSEN) {
    throw new ApiError("too_many", 0, strings.table.tooManyToDownload(MOST_CHOSEN));
  }
  const response = await fetch(urlOf(path, { query })).catch(() => {
    throw noAnswer(false);
  });
  if (!response.ok) {
    throw errorFrom(response.status, await response.json().catch(() => null), false);
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = nameIn(response.headers.get("Content-Disposition"));
  link.click();
  // Not at once: some browsers start reading the file a little later.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

function nameIn(disposition: string | null): string {
  return /filename="([\w.-]+)"/.exec(disposition ?? "")?.[1] ?? "anueron.xlsx";
}
