import type { Schemas } from "../../api/client.ts";
import { formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";

interface CallLineProps {
  lines: readonly Schemas["TranscriptLine"][];
  /** The parts that can be heard in the clip. */
  quotes: readonly Schemas["Quote"][];
  width: number;
}

/** Who spoke when over the whole call, the agent above the caller, with the clip marked. */
export function CallLine({ lines, quotes, width }: CallLineProps) {
  const length = Math.max(1, ...lines.map(({ end_ms }) => end_ms));
  const at = (ms: number) => (ms / length) * width;
  const turns = lines.filter(({ speaker }) => speaker === "contact").length;
  return (
    <svg
      className="call-line"
      viewBox={`0 0 ${String(width)} 22`}
      width={width}
      height="22"
      role="img"
      aria-label={strings.evidence.callLine(formatPosition(length), turns)}
    >
      {lines.map(({ id, speaker, start_ms, end_ms }) => (
        <rect
          key={id}
          className={speaker}
          x={at(start_ms)}
          y={speaker === "agent" ? 4 : 12}
          width={Math.max(2, at(end_ms - start_ms))}
          height="5"
          rx="1.5"
        />
      ))}
      {quotes.map(({ utterance_id, start_ms, end_ms }) => (
        <rect
          key={utterance_id}
          className="clip"
          x={Math.max(1, at(start_ms) - 2)}
          y="1"
          width={Math.max(6, at(end_ms - start_ms) + 2)}
          height="20"
          rx="3"
        />
      ))}
    </svg>
  );
}
