import { api, type Schemas } from "../../api/client.ts";
import type { Kind } from "./plan.ts";

export const FILE_TYPES = [".xlsx", ".csv", ".pdf"] as const;

/** As in `app/files/formats.py`. */
const MAX_FILE_BYTES = 2_000_000;

export type Refusal = "unsupported" | "tooLarge";

/** What was read from a file, together with the file. */
export interface ReadFile {
  file: File;
  reading: Schemas["FileReading"];
}

/** Only to answer at once. The server looks at the content. */
export function refusalOf({ name, size }: Pick<File, "name" | "size">): Refusal | null {
  const isKnown = FILE_TYPES.some((type) => name.toLowerCase().endsWith(type));
  if (!isKnown) return "unsupported";
  return size > MAX_FILE_BYTES ? "tooLarge" : null;
}

/** Saves nothing. */
export async function readFile(kind: Kind, file: File): Promise<ReadFile> {
  const input = { query: { kind }, body: file, savesNothing: true };
  return { file, reading: await api("post", "/api/v1/files/read", input) };
}
