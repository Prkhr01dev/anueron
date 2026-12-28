import type { Schemas } from "../../api/client.ts";

/**
 * What the owner sees about a call and the demo. A shared call can always be taken back, also when
 * the demo no longer shows it. "none": the demo is not about this business.
 */
export function sharingState({
  is_shared,
  why_not,
}: Pick<Schemas["Sharing"], "is_shared" | "why_not">): "none" | "shown" | "marked" | "private" {
  if (is_shared) return why_not ? "marked" : "shown";
  return why_not === "no_demo" ? "none" : "private";
}
