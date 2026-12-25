import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { LiveCall } from "./LiveCall.tsx";
import { TestCallSetup } from "./TestCallSetup.tsx";
import { useTestCall } from "./useTestCall.ts";

const { calls } = strings;

export function TestCallPage() {
  const { call, error, start, end, setMuted, reset } = useTestCall();
  return (
    <Page
      title={calls.test.title}
      intro={calls.test.intro}
      back={{ href: "/calls", label: calls.title }}
    >
      <Notice>
        <p>
          <strong>{calls.test.cost}</strong>
        </p>
        <p>{calls.test.microphone}</p>
      </Notice>
      {call ? (
        <LiveCall call={call} onEnd={end} onMute={setMuted} onAnother={reset} />
      ) : (
        <TestCallSetup error={error} onStart={(chosen) => void start(chosen)} />
      )}
    </Page>
  );
}
