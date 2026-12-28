import { useEffect, useEffectEvent, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useKeys } from "../../app/useKeys.ts";
import { Link } from "../../app/router.tsx";
import { useWidth } from "../../components/charts/useWidth.ts";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { SpokenValue } from "../../components/SpokenValue.tsx";
import { findSpoken } from "../../components/spoken.ts";
import { formatPosition } from "../../format.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { CallLine } from "./CallLine.tsx";
import { linkTo } from "./links.ts";
import { useClip, type Clip } from "./useClip.ts";
import { usePeaks } from "./usePeaks.ts";
import { Wave } from "./Wave.tsx";

const { evidence } = strings;
/** What the times beside the wave need. */
const TIME_WIDTH = 118;

interface Words {
  quotes: readonly Pick<Schemas["Quote"], "speaker" | "text">[];
  /** Underlined where it stands in the words. */
  value?: Json;
  unit?: string | null;
}

interface VoiceStripProps extends Words {
  valueId: string;
  /** What the clip proves, for people who hear the button and not its surroundings. */
  name: string;
  callId: string;
  quotes: readonly Schemas["Quote"][];
}

/** Beside others in a list. Its sound is loaded only when somebody plays it. */
export function VoiceStrip({ valueId, callId, ...props }: VoiceStripProps) {
  const { clip, wasPlayed } = useWasPlayed(useClip(valueId));
  return (
    <Strip {...props} clip={clip} loadsWave={wasPlayed} place={{ callId, quotes: props.quotes }} />
  );
}

/** The clip, and whether somebody has played it since it is on the screen. */
export function useWasPlayed(clip: Clip): { clip: Clip; wasPlayed: boolean } {
  const [wasPlayed, setWasPlayed] = useState(false);
  const toggle = () => {
    setWasPlayed(true);
    clip.toggle();
  };
  return { clip: { ...clip, toggle }, wasPlayed };
}

interface MainVoiceStripProps extends VoiceStripProps {
  /** The whole call, once it is known. */
  lines: readonly Schemas["TranscriptLine"][] | undefined;
  /** Plays at once when this is above 0, and again each time it grows. */
  plays: number;
}

/** The one that a screen is about: the space bar plays it, and it shows its place in the call. */
export function MainVoiceStrip({ valueId, callId, lines, plays, ...props }: MainVoiceStripProps) {
  const clip = useClip(valueId);
  useKeys({ " ": clip.toggle });
  const play = useEffectEvent(clip.toggle);
  useEffect(() => {
    if (plays > 0) play();
  }, [plays]);
  return (
    <Strip
      {...props}
      clip={clip}
      loadsWave
      place={{ callId, quotes: props.quotes, lines: lines ?? [] }}
    />
  );
}

/** Where in the call the words were said. */
interface Place {
  callId: string;
  quotes: readonly Schemas["Quote"][];
  /** Left out where the whole call is not drawn. */
  lines?: readonly Schemas["TranscriptLine"][];
}

interface StripProps extends Words {
  name: string;
  clip: Clip;
  loadsWave: boolean;
  /** Left out where nobody may learn it. */
  place?: Place;
}

/** The one dark surface of the product. It always means that a person said this. */
export function Strip({ name, clip, loadsWave, place, ...words }: StripProps) {
  const peaks = usePeaks(clip.sound.src, loadsWave);
  const { ref, width } = useWidth<HTMLDivElement>();
  const { label, isPlaying, isBusy, error, toggle, position, length, sound } = clip;
  const heard = length ? position / length : 0;
  const lines = place?.lines;
  return (
    <>
      <div className="strip">
        <button
          type="button"
          className="play"
          aria-label={`${label}: ${name}`}
          aria-disabled={isBusy || undefined}
          onClick={() => {
            if (!isBusy) toggle();
          }}
        >
          <Icon name={isPlaying ? "stop" : "play"} />
        </button>
        <div ref={ref} className="strip-main">
          <Quotes {...words} />
          <div className="strip-wave">
            <Wave peaks={peaks} width={width - TIME_WIDTH} heard={isPlaying ? heard : 0} />
            <Times {...{ place, isPlaying, position, length }} />
          </div>
          {lines && (
            <CallLine lines={lines} quotes={lines.length ? place.quotes : []} width={width} />
          )}
        </div>
      </div>
      <audio {...sound} />
      <ErrorNotice error={error} />
    </>
  );
}

/** What was said, each time in its speaker's own words. */
export function Quotes({ quotes, value = null, unit = null }: Words) {
  // A corrected value stands in more than one quote. The last one is what counts.
  const marked = quotes.findLast(({ text }) => findSpoken(text, value, unit));
  return quotes.map((quote, index) => (
    // The words of a call never change their order.
    <blockquote key={index} className={index < quotes.length - 1 ? "earlier" : undefined}>
      {quote.speaker === "agent" && <span>{strings.calls.speakers.agent}</span>}
      <p>
        <SpokenValue text={quote.text} value={quote === marked ? value : null} unit={unit} />
      </p>
    </blockquote>
  ));
}

interface TimesProps {
  place: Place | undefined;
  isPlaying: boolean;
  position: number;
  length: number | null;
}

function Times({ place, isPlaying, position, length }: TimesProps) {
  const first = place?.quotes[0];
  const last = place?.quotes.at(-1);
  if (isPlaying && length !== null) {
    return (
      <span className="strip-time">
        <b>{formatPosition(position)}</b> / {formatPosition(length)}
      </span>
    );
  }
  if (!first || !last) return null;
  return (
    <Link className="strip-time" href={linkTo(place.callId, last)} title={evidence.hearLine}>
      {evidence.saidAt(formatPosition(first.start_ms), formatPosition(last.end_ms))}
    </Link>
  );
}
