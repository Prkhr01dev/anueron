import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useId, type ReactNode } from "react";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { contactQuery, planQuery } from "./queries.ts";
import { addressOf, mailtoFor, planStateOf } from "./state.ts";

const text = strings.plan;

export function PlanPage() {
  const plan = useQuery(planQuery);
  const state = planStateOf(plan);
  return (
    <Page title={text.title}>
      <div className="grid max-w-[60rem] grid-cols-[minmax(0,1fr)] gap-7">
        <header className="grid gap-2 pt-3">
          <h2 className="text-(length:--text-request) leading-[1.15]">{text.comingSoon}</h2>
          <p className="text-muted-foreground">
            {state === "full" ? text.nothingChanges : text.untilThen}
          </p>
        </header>
        <WhatYouHave plan={plan} />
        <PaidPlans />
        <ContactUs isMainStep={state === "used"} />
      </div>
    </Page>
  );
}

function WhatYouHave({ plan }: { plan: UseQueryResult<Schemas["PlanDetail"]> }) {
  const { now } = text;
  const minutes = plan.data?.call_minutes ?? 0;
  switch (planStateOf(plan)) {
    case "loading":
      return (
        <section className="card" aria-label={now.label}>
          <Bones lines={2} />
        </section>
      );
    case "failed":
      return (
        <Notice tone="danger">
          {now.failed}{" "}
          <button type="button" className="text-link" onClick={() => void plan.refetch()}>
            {now.tryAgain}
          </button>
        </Notice>
      );
    case "unused":
      return (
        <Have
          icon="mic"
          title={now.unused.title(plan.data?.free_calls_left ?? 0)}
          text={now.unused.text(minutes)}
        >
          <Link className="button dark" href="/calls/new">
            {now.unused.action}
          </Link>
        </Have>
      );
    case "used":
      return (
        <Have icon="check" title={now.used.title} text={now.used.text}>
          <Link className="button" href="/calls">
            {now.used.action}
          </Link>
        </Have>
      );
    case "full":
      return <Have icon="check" title={now.full.title} text={now.full.text(minutes)} />;
  }
}

interface HaveProps {
  icon: IconName;
  title: string;
  text: string;
  /** The next step. */
  children?: ReactNode;
}

function Have({ icon, title, text: explanation, children }: HaveProps) {
  return (
    <section
      className="flex flex-col gap-x-5 gap-y-3.5 rounded-xl border px-5 py-4 sm:flex-row sm:items-center"
      aria-label={text.now.label}
    >
      <div className="flex flex-1 gap-3.5">
        <Icon name={icon} />
        <div className="min-w-0">
          <p className="font-semibold">{title}</p>
          <p className="text-muted-foreground">{explanation}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

function PaidPlans() {
  const id = useId();
  const { paid } = text;
  return (
    <section className="grid grid-cols-[minmax(0,1fr)] gap-3" aria-labelledby={id}>
      <div className="split">
        <h2 id={id}>{paid.title}</h2>
        <Tag icon="clock" text={paid.tag} />
      </div>
      <div className="rounded-xl border">
        <ul className="divide-y lg:grid lg:grid-cols-3 lg:grid-rows-[repeat(4,auto)_1fr] lg:divide-x lg:divide-y-0">
          {paid.plans.map((plan) => (
            <PaidPlan key={plan.name} {...plan} />
          ))}
        </ul>
        <p className="border-t px-5 py-3 text-sm text-faint">{paid.note}</p>
      </div>
    </section>
  );
}

/** Its name, price and list stand on one line with those of the other plans. */
function PaidPlan({ name, audience, price, terms, holds }: (typeof text.paid.plans)[number]) {
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 p-5 lg:row-span-5 lg:grid-cols-1 lg:grid-rows-subgrid">
      <h3 className="font-heading text-(length:--text-section) leading-[1.3] font-normal">
        {name}
      </h3>
      <p className="row-start-2 text-sm text-muted-foreground lg:row-start-auto">{audience}</p>
      <p className="col-start-2 row-start-1 text-right font-heading text-(length:--text-section) leading-[1.3] whitespace-nowrap lining-nums lg:col-start-auto lg:row-start-auto lg:mt-5 lg:text-left lg:text-(length:--text-request) lg:leading-[1.15]">
        {price}
      </p>
      <p className="col-start-2 row-start-2 text-right text-sm text-muted-foreground lg:col-start-auto lg:row-start-auto lg:text-left">
        {terms}
      </p>
      <ul className="col-span-full mt-4 grid content-start gap-2">
        {holds.map((each) => (
          <li key={each} className="flex gap-2">
            <span className="mt-0.5 text-faint">
              <Icon name="check" look="small" />
            </span>
            {each}
          </li>
        ))}
      </ul>
    </li>
  );
}

function ContactUs({ isMainStep }: { isMainStep: boolean }) {
  const id = useId();
  const email = addressOf(useQuery(contactQuery));
  const { contact } = text;
  return (
    <section
      className="flex flex-col gap-x-5 gap-y-3.5 sm:flex-row sm:items-center"
      aria-labelledby={id}
    >
      <div className="grid min-w-0 flex-1 gap-1">
        <h2 id={id}>{contact.title}</h2>
        {email === undefined && <Bones lines={2} />}
        {email === null && <p className="text-muted-foreground">{contact.unknown}</p>}
        {email && (
          <>
            <p className="text-muted-foreground">{contact.text}</p>
            <p className="text-sm wrap-anywhere">
              <span className="text-faint">{contact.address}</span> {email}
            </p>
          </>
        )}
      </div>
      {email && (
        <a className={isMainStep ? "button dark" : "button"} href={mailtoFor(email)}>
          {contact.action}
        </a>
      )}
    </section>
  );
}
