import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { strings } from "../../strings/index.ts";
import { Part, Question, type SectionProps } from "./Block.tsx";
import { Costs } from "./Costs.tsx";
import { decidedListOf, listOf, qualityQuery, type Scope } from "./queries.ts";

const { trust } = strings.dashboard;

type Counts = Schemas["QualityCounts"];

/** Section 6. */
export function CanITrustIt({ scope, isOptional }: Omit<SectionProps, "hasBefore">) {
  const query = useQuery(qualityQuery(scope));
  const now = query.data?.now;
  const isEmpty = now && valuesIn(now) === 0 && now.approved === 0;
  if (isOptional && (isEmpty ?? query.isPending)) return null;
  return (
    <Question title={query.data?.costs ? trust.titleWithCosts : trust.title}>
      <Part name={trust.part} query={query}>
        {({ now, costs }) => (
          <div className="trust-parts">
            <Values now={now} scope={scope} />
            <Decisions now={now} scope={scope} />
            {costs && <Costs costs={costs} />}
          </div>
        )}
      </Part>
    </Question>
  );
}

interface PartProps {
  now: Counts;
  scope: Scope;
}

function valuesIn({ values }: Counts): number {
  return values.reduce((sum, { values }) => sum + values, 0);
}

function Values({ now, scope }: PartProps) {
  const all = valuesIn(now);
  const verified = now.values.find(({ status }) => status === "verified")?.values ?? 0;
  const figure = trust.of(verified, all);
  return (
    <section>
      <h3>{trust.checked}</h3>
      {all === 0 ? (
        <p className="muted">{trust.none}</p>
      ) : (
        <>
          <p className="dash-figure">
            {verified > 0 ? (
              <Link href={listOf("/calls", scope, { value: "verified" })}>{figure}</Link>
            ) : (
              figure
            )}
          </p>
          <p className="muted">{trust.verified}</p>
        </>
      )}
    </section>
  );
}

function Decisions({ now: { approved, changed }, scope }: PartProps) {
  const isChanged = changed > 0;
  return (
    <section>
      <h3>{trust.decisions}</h3>
      {approved === 0 ? (
        <p className="muted">{trust.noneApproved}</p>
      ) : (
        <>
          <p className="dash-figure">
            <Link
              href={decidedListOf(scope, {
                status: "approved",
                ...(isChanged && { changed: "yes" }),
              })}
            >
              {isChanged ? trust.of(changed, approved) : trust.all(approved)}
            </Link>
          </p>
          <p className="muted">{isChanged ? trust.changed : trust.asHeard}</p>
        </>
      )}
    </section>
  );
}
