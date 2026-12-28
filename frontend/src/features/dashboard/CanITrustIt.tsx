import { useQuery } from "@tanstack/react-query";
import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import type { Look } from "../../components/charts/parts.ts";
import { ShareBar } from "../../components/charts/ShareBar.tsx";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { Nothing, Panel } from "./Block.tsx";
import { Costs } from "./Costs.tsx";
import { decidedListOf, listOf, qualityQuery, type Scope } from "./queries.ts";

const { trust } = strings.dashboard;

type Counts = Schemas["QualityCounts"];
type Status = Schemas["ValueStatus"];

/** What was heard, what a person still has to hear, and what nobody said. */
const PARTS: readonly { status: Status; look: Look; icon: IconName; tone: string }[] = [
  { status: "verified", look: "approved", icon: "verified", tone: "good" },
  { status: "needs_review", look: "waiting", icon: "warning", tone: "attention" },
  { status: "not_stated", look: "rest", icon: "unsaid", tone: "" },
  { status: "refused", look: "unclear", icon: "refused", tone: "" },
];

export function CanITrustIt({ scope }: { scope: Scope }) {
  const query = useQuery(qualityQuery(scope));
  const toHear = query.data ? countOf(query.data.now, "needs_review") : 0;
  return (
    <Panel
      title={trust.title}
      query={query}
      foot={
        toHear > 0 && (
          <Link
            className="text-link small"
            href={urlOf("/calls", { query: { needs: "value_check" } })}
          >
            {trust.listen}
          </Link>
        )
      }
    >
      {({ now, costs }) => (
        <>
          <Values now={now} scope={scope} />
          <Decisions now={now} scope={scope} />
          {costs && <Costs costs={costs} />}
        </>
      )}
    </Panel>
  );
}

interface PartProps {
  now: Counts;
  scope: Scope;
}

function countOf({ values }: Counts, status: Status): number {
  return values.find((each) => each.status === status)?.values ?? 0;
}

function Values({ now, scope }: PartProps) {
  const parts = PARTS.map((part) => ({ ...part, count: countOf(now, part.status) })).filter(
    ({ count, status }) => count > 0 || status === "verified",
  );
  if (parts.every(({ count }) => count === 0)) return <Nothing>{trust.none}</Nothing>;
  return (
    <div className="card-body trust-values">
      <ShareBar parts={parts} isThick />
      <ul>
        {parts.map(({ status, count, icon, tone }) => (
          <li key={status}>
            <Link href={listOf("/calls", scope, { value: status })}>
              <span className={`status ${tone}`}>
                <Icon name={icon} look="small" />
              </span>
              <span>
                <strong>{count === 0 ? strings.common.none : count}</strong> {trust.values[status]}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Decisions({ now: { approved, changed, decided }, scope }: PartProps) {
  if (decided === 0) return null;
  const isChanged = changed > 0;
  return (
    <div className="trust-line">
      <Link href={decidedListOf(scope, { status: "all" })}>
        {trust.decided(approved, decided - approved)}
      </Link>
      {approved > 0 && (
        <Link
          href={decidedListOf(scope, {
            status: "approved",
            ...(isChanged && { changed: "yes" }),
          })}
        >
          {isChanged ? trust.changed(changed, approved) : trust.asHeard(approved)}
        </Link>
      )}
    </div>
  );
}
