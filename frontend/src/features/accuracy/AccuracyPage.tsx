import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import type { Schemas } from "../../api/client.ts";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Tag } from "../../components/Tag.tsx";
import {
  Frame,
  FrameFooter,
  FrameHeader,
  FramePanel,
  FrameTitle,
} from "../../components/ui/Frame.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { MetricTable, type Metric } from "./MetricTable.tsx";
import { accuracyQuery } from "./queries.ts";
import { Round } from "./Rounds.tsx";

const text = strings.accuracy;

type Calls = Schemas["CallResults"];

/** How accurate the product is, with every mistake. The same for every business (FR-15). */
export function AccuracyPage() {
  const query = useQuery(accuracyQuery);
  return (
    <Page title={text.title} back={{ href: "/dashboard", label: strings.dashboard.title }}>
      <div className="grid max-w-[60rem] grid-cols-[minmax(0,1fr)] gap-6">
        <header className="grid gap-2 pt-3">
          <h2 className="text-(length:--text-request) leading-[1.15]">{text.sentence}</h2>
          <p className="max-w-[44rem] text-muted-foreground">
            <strong className="font-semibold text-foreground">{strings.shell.simulated}.</strong>{" "}
            {text.intro}
          </p>
        </header>
        <QueryView query={query}>{(accuracy) => <Report {...accuracy} />}</QueryView>
      </div>
    </Page>
  );
}

function Report({ metrics, calls, is_calls_file_broken, rounds }: Schemas["Accuracy"]) {
  const [newest, ...older] = rounds;
  // One line above the table says why there are none, instead of one in every row.
  const shown = calls ? metrics : metrics.map(withoutReason);
  return (
    <>
      {is_calls_file_broken && <Notice tone="danger">{text.broken}</Notice>}
      {!calls && !is_calls_file_broken && <Notice>{text.noCalls}</Notice>}
      <Frame>
        <Head title={text.results.title} />
        <MetricTable
          label={text.results.title}
          metrics={shown}
          without={is_calls_file_broken ? text.unreadable : undefined}
        />
        {calls && <HowMeasured calls={calls} />}
      </Frame>
      {calls && (
        <>
          <Frame>
            <Head title={text.errors.title} />
            <FramePanel>
              <Mistakes errors={calls.errors} />
            </FramePanel>
          </Frame>
          {calls.playbooks.map(({ playbook, results }) => (
            <Frame key={playbook}>
              <Head title={text.playbook(humanise(playbook))} />
              <MetricTable label={humanise(playbook)} metrics={named(results, metrics)} isShort />
            </Frame>
          ))}
        </>
      )}
      {newest && (
        <Frame>
          <Head title={text.assistant.title} />
          <FramePanel>
            <Round round={newest} />
          </FramePanel>
          <FrameFooter>{text.assistant.caution}</FrameFooter>
        </Frame>
      )}
      <Practice
        tuning={calls?.tuning ?? null}
        metrics={metrics}
        older={older}
        without={is_calls_file_broken ? text.unreadable : text.notMeasured}
      />
    </>
  );
}

function Head({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <FrameHeader>
      <FrameTitle>{title}</FrameTitle>
      {children}
    </FrameHeader>
  );
}

function withoutReason(metric: Metric): Metric {
  return metric.metric === "consultant" ? metric : { ...metric, reason: null };
}

/** The saved results name only the metric. Its words and target are said once, by the server. */
function named(results: readonly Schemas["Result"][], metrics: readonly Metric[]): Metric[] {
  return metrics.flatMap((metric) => {
    const result = results.find((each) => each.metric === metric.metric);
    return result ? [{ ...metric, ...result }] : [];
  });
}

function HowMeasured({ calls }: { calls: Calls }) {
  const { made, planned, commit, has_uncommitted_changes, versions, changed_cards } = calls;
  return (
    <FrameFooter className="grid gap-1 wrap-anywhere">
      <p>{text.calls.count(made, planned)}</p>
      <p>{text.calls.version(commit, has_uncommitted_changes)}</p>
      {versions.length > 0 && (
        <p>{text.calls.models(versions.map(({ model, prompt }) => `${model} (${prompt})`))}</p>
      )}
      {changed_cards.length > 0 && <p>{text.calls.changedCards(changed_cards)}</p>}
    </FrameFooter>
  );
}

function Mistakes({ errors }: { errors: readonly string[] }) {
  if (errors.length === 0) return <p>{text.errors.none}</p>;
  return (
    <ul className="grid list-disc gap-1.5 pl-5 wrap-anywhere">
      {/* Two mistakes can read the same, and the list never changes. */}
      {errors.map((error, index) => (
        <li key={index}>{error}</li>
      ))}
    </ul>
  );
}

interface PracticeProps {
  tuning: Schemas["TuningResults"] | null;
  metrics: readonly Metric[];
  older: readonly Schemas["ConsultantRound"][];
  without: string;
}

/** Apart from the results, because Anueron was changed after somebody had looked at these. */
function Practice({ tuning, metrics, older, without }: PracticeProps) {
  const { practice } = text;
  return (
    <Frame>
      <Head title={practice.title}>
        <Tag tone="attention" text={practice.note} />
      </Head>
      <FramePanel className="grid gap-2">
        <p>{practice.text}</p>
        <h3 className="mt-3">{practice.calls}</h3>
        {tuning ? (
          <p className="text-muted-foreground">{practice.count(tuning.made, tuning.listed)}</p>
        ) : (
          <p>
            <Tag text={without} />
          </p>
        )}
      </FramePanel>
      {tuning && (
        <>
          <div className="border-y">
            <MetricTable label={practice.calls} metrics={named(tuning.results, metrics)} isShort />
          </div>
          <FramePanel>
            <Mistakes errors={tuning.errors} />
          </FramePanel>
        </>
      )}
      {older.map((round) => (
        <FramePanel key={round.number} className="border-t">
          <Round round={round} />
        </FramePanel>
      ))}
      <FrameFooter>{practice.language}</FrameFooter>
    </Frame>
  );
}
