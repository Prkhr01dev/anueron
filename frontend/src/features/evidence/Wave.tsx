import { peaksOf } from "./wave.ts";

const STEP = 5;
const HEIGHT = 34;

interface WaveProps {
  /** Undefined until the clip has been read: then the line is flat. It is never made up. */
  peaks: Float32Array | undefined;
  width: number;
  /** How much of the clip has been heard, from 0 to 1. */
  heard: number;
}

export function Wave({ peaks, width, heard }: WaveProps) {
  const count = Math.max(0, Math.floor(width / STEP));
  const bars = peaksOf(peaks ? [peaks] : [], count);
  return (
    <svg
      className="wave"
      viewBox={`0 0 ${String(count * STEP)} ${String(HEIGHT)}`}
      width={count * STEP}
      height={HEIGHT}
      aria-hidden="true"
    >
      {bars.map((peak, index) => {
        const height = Math.max(2, peak * HEIGHT);
        return (
          <rect
            key={index}
            className={index < heard * count ? "heard" : undefined}
            x={index * STEP}
            y={(HEIGHT - height) / 2}
            width="2.5"
            height={height}
            rx="1.25"
          />
        );
      })}
    </svg>
  );
}
