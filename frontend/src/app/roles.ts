import type { Role } from "../api/client.ts";

/** These only decide what to show. The server decides what is allowed. */
export const STAFF: readonly Role[] = ["owner", "manager"];
export const OWNER: readonly Role[] = ["owner"];
export const EVERYONE: readonly Role[] = ["owner", "manager", "demo"];
