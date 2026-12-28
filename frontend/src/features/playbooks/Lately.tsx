import { useQuery } from "@tanstack/react-query";
import { Link } from "../../app/router.tsx";
import { daysOf } from "../../components/period.ts";
import { formatCount } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { callFiguresQuery, listOf } from "../dashboard/queries.ts";
import type { Spec } from "./draft.ts";

const { playbooks } = strings;
/** The one action that ends in an order. */
const ORDERS = "create_order";

/** How the calls of one playbook went. Each number opens the calls behind it. */
export function Lately({ id, spec }: { id: string; spec: Spec | null }) {
  const scope = { days: daysOf("7d"), playbook: id, direction: null };
  const { data, error } = useQuery(callFiguresQuery(scope));
  // Beside what the page is about. When it cannot be loaded, nothing here is missed.
  if (error && !data) return null;
  if (!data) return <div className="h-11" />;
  const { calls, completed, with_order } = data.path;
  if (calls === 0) {
    return <p className="flex min-h-11 items-center text-faint">{playbooks.noCalls}</p>;
  }
  const figures: { name: string; count: number; extra: Record<string, string> }[] = [
    { name: playbooks.figures.calls, count: calls, extra: {} },
    { name: playbooks.figures.completed, count: completed, extra: { step: "completed" } },
    // An older version may have created some although the shown one cannot.
    ...(with_order > 0 || spec?.actions?.some(({ use }) => use === ORDERS)
      ? [{ name: playbooks.figures.orders, count: with_order, extra: { step: "order" } }]
      : []),
  ];
  return (
    <div className="grid gap-1">
      <p className="text-xs text-faint">{playbooks.lately}</p>
      <dl className="relative z-1 flex flex-wrap gap-x-7 gap-y-2">
        {figures.map(({ name, count, extra }) => (
          <div key={name} className="relative flex flex-col-reverse">
            <dt className="text-xs text-muted-foreground">{name}</dt>
            <dd className="font-heading text-2xl leading-tight">
              {count > 0 ? (
                <Link
                  className="plain-link after:absolute after:-inset-1.5"
                  href={listOf("/calls", scope, extra)}
                >
                  {formatCount(count)}
                </Link>
              ) : (
                count
              )}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
