import { useQuery } from "@tanstack/react-query";
import { useState, type Dispatch, type SetStateAction } from "react";
import type { Schemas } from "../../api/client.ts";
import { useMedia } from "../../app/useIsPhone.ts";
import { useKeys } from "../../app/useKeys.ts";
import { useLeaveGuard } from "../../app/useLeaveGuard.tsx";
import { Bones } from "../../components/Bones.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { toast } from "../../components/toast.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { callQuery } from "../calls/queries.ts";
import { CaseDetails } from "./CaseDetails.tsx";
import { CaseHead, useHeading } from "./CaseHead.tsx";
import { Context } from "./Context.tsx";
import { DeliverTo } from "./DeliverTo.tsx";
import { DecisionBar, SettledBar } from "./DecisionBar.tsx";
import { Exchange } from "./Exchange.tsx";
import { nameOf } from "./Inbox.tsx";
import { Ledger } from "./Ledger.tsx";
import { LedgerEditor } from "./LedgerEditor.tsx";
import {
  amountText,
  firstShort,
  firstToCheck,
  linesOf,
  problemsOf,
  saidAddress,
  shortOf,
} from "./lines.ts";
import { originalPayloadOf } from "./payload.ts";
import { Proof } from "./Proof.tsx";
import { proposalQuery, REQUEST_ID } from "./queries.ts";
import { Sentence } from "./Sentence.tsx";
import { STEP_FORM } from "./StepForm.tsx";
import { ApproveStep, DeclineStep, EditLinesStep, EditPayloadStep } from "./steps.tsx";
import { spokenAmount, useNamedLines } from "./useNamedLines.ts";
import { useStep } from "./useStep.ts";
import { Warnings } from "./Warnings.tsx";

const { approvals } = strings;

type Proposal = Schemas["ProposalDetail"];

interface ApprovalDetailProps {
  id: string;
  /** Back to the list, on phones. */
  listHref: string;
  /** Another request that waits, for when this one is decided. */
  nextHref: string | undefined;
  /** While a step is open, the keys of the list are off. */
  onStep: (isOpen: boolean) => void;
  onDecided: (decided: Proposal) => void;
}

export function ApprovalDetail({ id, ...rest }: ApprovalDetailProps) {
  const query = useQuery(proposalQuery(id));
  // What another screen loaded a while ago is shown at once, but nobody may approve it yet.
  const { isError, isFetching, isStale, isFetchedAfterMount } = query;
  const isOld = isError || (isStale && isFetching && !isFetchedAfterMount);
  const loading = (
    <div className="case">
      <div className="case-body">
        <Bones lines={9} />
      </div>
    </div>
  );
  return (
    <QueryView
      query={query}
      loading={loading}
      missing={{
        name: approvals.oneRequest,
        list: { href: rest.listHref, label: approvals.title },
      }}
    >
      {(proposal) => <Case current={proposal} isOld={isOld} {...rest} />}
    </QueryView>
  );
}

type CaseProps = Omit<ApprovalDetailProps, "id"> & { current: Proposal; isOld: boolean };

function Case({ current, isOld, listHref, nextHref, onStep, onDecided }: CaseProps) {
  const [chosen, setChosen] = useState<Chosen>(() => ({
    line: firstToCheck(linesOf(current)?.lines ?? [], shortOf(current)),
    plays: 0,
  }));
  const { step, change, begin, cancel, end } = useStep(current, {
    isOld,
    onStep,
    onBegin: (kind, from) => {
      if (kind !== "edit" || from.status === "needs_review") return;
      const line = firstShort(linesOf(from)?.lines ?? [], shortOf(from));
      if (line >= 0) setChosen({ line, plays: 0 });
    },
  });
  const proposal = step?.proposal ?? current;
  const { call_id: callId, decision } = proposal;
  const call = useQuery(callQuery(callId));
  const heading = useHeading(nameOf(proposal));
  const guard = useLeaveGuard(step?.hasChanged ?? false);
  const { subject, lines, amountKey, catalogue, selected, select, hear } = useSubject(
    proposal,
    step === null,
    [chosen, setChosen],
  );
  const hasColumn = useMedia("(min-width: 1241px)");
  const context = (
    <aside className="context" aria-label={approvals.context}>
      <Context proposal={proposal} />
    </aside>
  );
  const stepProps = {
    proposal,
    onReload: (newest: Proposal) => step && begin(step.kind, newest),
    onCancel: cancel,
    onSaved: (saved: Proposal) => {
      end();
      if (saved.decision) onDecided(saved);
      else toast(approvals.saved, REQUEST_ID);
    },
  };
  // A new version starts its step again, without the error of the one before.
  const key = proposal.version;

  return (
    <>
      <div
        className="case"
        onKeyDown={(event) => {
          // Also from inside a field, where the keys of the page are silent.
          if (event.key !== "Escape" || !step) return;
          event.preventDefault();
          cancel();
        }}
      >
        <div className="case-scroll">
          <article className="case-body">
            <CaseHead proposal={proposal} call={call.data} listHref={listHref} />
            <Sentence {...{ heading, proposal, lines, amountKey }} onHear={hear} />
            {!decision && <Warnings proposal={proposal} />}
            {subject && (
              <Proof
                {...subject}
                isAnswer={lines === null}
                callId={callId}
                lines={call.data?.transcript}
              />
            )}
            {lines && step?.kind === "edit" && (
              <LedgerEditor
                form={STEP_FORM}
                drafts={step.drafts}
                problems={step.isMarked ? problemsOf(step.drafts, amountKey) : new Map()}
                {...{ amountKey, catalogue, selected }}
                onChange={(drafts) => change({ drafts, hasChanged: true })}
              />
            )}
            {lines && step?.kind !== "edit" && (
              <Ledger
                {...{ proposal, lines, amountKey, selected }}
                onSelect={select}
                onHear={hear}
              />
            )}
            {lines && (
              <DeliverTo
                proposal={proposal}
                {...(step?.kind === "edit" && {
                  draft: step.address,
                  onChange: (address: string) => change({ address, hasChanged: true }),
                })}
              />
            )}
            <Exchange call={call} quotes={subject?.evidence?.quotes ?? []} />
            <CaseDetails
              proposal={proposal}
              shown={[
                subject?.evidence,
                saidAddress(proposal),
                ...(lines ?? []).map(({ evidence }) => evidence),
              ].flatMap((each) => each?.id ?? [])}
            />
          </article>
          {!hasColumn && context}
        </div>
        {decision && (
          <SettledBar proposalId={proposal.id} decision={decision} nextHref={nextHref} />
        )}
        {!decision && !step && (
          <DecisionBar
            proposal={proposal}
            isOld={isOld}
            onStart={(kind) => begin(kind, proposal)}
          />
        )}
        {step?.kind === "approve" && <ApproveStep key={key} {...stepProps} isOld={isOld} />}
        {step?.kind === "decline" && <DeclineStep key={key} {...stepProps} />}
        {step?.kind === "edit" && !lines && <EditPayloadStep key={key} {...stepProps} />}
        {step?.kind === "edit" && lines && (
          <EditLinesStep
            key={key}
            {...stepProps}
            drafts={step.drafts}
            address={step.address}
            amountKey={amountKey}
            isMarked={step.isMarked}
            onMark={() => change({ isMarked: true })}
          />
        )}
      </div>
      {hasColumn && context}
      {guard}
    </>
  );
}

/** The marked line is always the one that the strip plays. */
interface Chosen {
  line: number;
  /** Grows with each press that plays it. */
  plays: number;
}

/** What the voice strip is about: the chosen line, or the one answer that the action saves. */
function useSubject(
  proposal: Proposal,
  hasKeys: boolean,
  [chosen, setChosen]: readonly [Chosen, Dispatch<SetStateAction<Chosen>>],
) {
  const found = linesOf(proposal);
  const { named, catalogue } = useNamedLines(found?.lines ?? []);
  const selected = Math.max(0, Math.min(chosen.line, named.length - 1));
  const select = (line: number) => setChosen({ line, plays: 0 });
  const moveBy = (by: number) => () =>
    select(Math.max(0, Math.min(named.length - 1, selected + by)));
  useKeys(hasKeys && named.length > 1 ? { ArrowDown: moveBy(1), ArrowUp: moveBy(-1) } : {});

  const amountKey = found?.amountKey ?? "quantity";
  const { plays } = chosen;
  const line = named[selected];
  return {
    subject: line
      ? {
          evidence: line.evidence,
          name: `${amountText(line.amount, line.unit, amountKey) ?? approvals.lines.unclear}, ${line.name ?? approvals.lines.unknown}`,
          ...spokenAmount(line),
          plays,
        }
      : answerOf(proposal, plays),
    lines: found && named,
    amountKey,
    catalogue,
    selected,
    select,
    hear: (at: number) => setChosen(({ plays: before }) => ({ line: at, plays: before + 1 })),
  };
}

/** For an action that saves one answer: the value that it came from, if there is one. */
function answerOf(proposal: Proposal, plays: number) {
  const parts = Object.values(originalPayloadOf(proposal));
  const evidence = proposal.values.find(
    ({ value }) => value !== null && parts.includes(value as Json),
  );
  if (!evidence) return null;
  const value = evidence.value as Json;
  return { evidence, name: nameOf(proposal), value, unit: null, plays };
}
