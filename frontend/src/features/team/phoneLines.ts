import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";

/** The numbers that the AI answers. Only owners may ask for them. */
export const phoneLinesQuery = queryOptions({
  queryKey: ["phone-lines"],
  queryFn: ({ signal }) => api("get", "/api/v1/phone-lines", { signal }),
});

/**
 * Whose phone rings when a caller asks for a person, or nobody's with null. Gives back the last
 * digits as the server has them now, or null when there is no number or it could not be read.
 */
export async function setManager(
  client: QueryClient,
  lineId: string,
  phone: string | null,
): Promise<string | null> {
  const lines = await linesAfter(client, () =>
    api("put", "/api/v1/phone-lines/{line_id}/manager", {
      path: { line_id: lineId },
      body: { phone },
    }),
  );
  return lines.find(({ id }) => id === lineId)?.manager_phone_last4 ?? null;
}

/** The next call to this number is answered with it. Calls that run now keep theirs. */
export async function setPlaybook(
  client: QueryClient,
  lineId: string,
  playbookId: string,
): Promise<void> {
  await linesAfter(client, () =>
    api("put", "/api/v1/phone-lines/{line_id}/playbook", {
      path: { line_id: lineId },
      body: { playbook_id: playbookId },
    }),
  );
}

/** The lines as the server has them after a change, or none when they could not be read. */
async function linesAfter(client: QueryClient, change: () => Promise<unknown>) {
  try {
    await change();
  } catch (error) {
    // It may have been saved after all.
    void client.invalidateQueries({ queryKey: phoneLinesQuery.queryKey });
    throw error;
  }
  // An answer already on its way would still have what was there before.
  await client.cancelQueries({ queryKey: phoneLinesQuery.queryKey });
  return client.query({ ...phoneLinesQuery, staleTime: 0 }).catch(() => []);
}

/** The playbooks that can answer a call. The server looks again. */
export function answering(
  playbooks: readonly Schemas["PlaybookSummary"][],
): readonly Schemas["PlaybookSummary"][] {
  return playbooks.filter(
    ({ published_version, spec }) =>
      published_version !== null && spec !== null && spec.direction !== "outbound",
  );
}

/** Why the server does not take this number, for below the field. Null for any other failure. */
export function refusalOf(error: Error | null): string | null {
  if (!(error instanceof ApiError) || (error.status !== 409 && error.status !== 422)) return null;
  return problemOf(error.problems, "phone") ?? error.message;
}
