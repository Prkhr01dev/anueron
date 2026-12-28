/** The newest of them, or the bars would run out of the cell. */
const MOST = 24;
const BAR = { width: 3, step: 6 };
const HEIGHT = 30;
const LEAST = 5;

/** One bar for each conversation, as high as it was long. The oldest is on the left. */
export function TalkWave({ lengths }: { lengths: readonly number[] }) {
  const shown = lengths.slice(-MOST);
  const longest = Math.max(...shown);
  if (shown.length === 0 || longest <= 0) return null;
  return (
    <svg
      width={shown.length * BAR.step - (BAR.step - BAR.width)}
      height={HEIGHT}
      aria-hidden="true"
    >
      {shown.map((length, index) => {
        const height = Math.max(LEAST, (length / longest) * HEIGHT);
        return (
          <rect
            key={index}
            className="data spoken"
            x={index * BAR.step}
            y={(HEIGHT - height) / 2}
            width={BAR.width}
            height={height}
            rx={BAR.width / 2}
          />
        );
      })}
    </svg>
  );
}
