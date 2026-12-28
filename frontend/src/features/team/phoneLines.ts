import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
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
  try {
    await api("put", "/api/v1/phone-lines/{line_id}/manager", {
      path: { line_id: lineId },
      body: { phone },
    });
  } catch (error) {
    // It may have been saved after all.
    void client.invalidateQueries({ queryKey: phoneLinesQuery.queryKey });
    throw error;
  }
  // An answer already on its way would still have the old number.
  await client.cancelQueries({ queryKey: phoneLinesQuery.queryKey });
  const lines = await client.query({ ...phoneLinesQuery, staleTime: 0 }).catch(() => []);
  return lines.find(({ id }) => id === lineId)?.manager_phone_last4 ?? null;
}

/** Why the server does not take this number, for below the field. Null for any other failure. */
export function refusalOf(error: Error | null): string | null {
  if (!(error instanceof ApiError) || (error.status !== 409 && error.status !== 422)) return null;
  return problemOf(error.problems, "phone") ?? error.message;
}
