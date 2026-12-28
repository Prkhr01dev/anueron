const HEIGHTS = [10, 16, 12, 24, 18, 40, 58, 76, 84, 68, 80, 52, 30, 20, 28, 14, 18, 10];
const BAR = { width: 5, step: 11 };
const HEIGHT = 84;
/** The seven in the middle are the voice. The others are what will come. */
const VOICE = { first: 5, last: 11 };

/** The one picture of the app, from the bars of its mark. For a page that has nothing yet. */
export function WaveArt() {
  return (
    <svg
      width={HEIGHTS.length * BAR.step - (BAR.step - BAR.width)}
      height={HEIGHT}
      aria-hidden="true"
    >
      {HEIGHTS.map((height, index) => (
        <rect
          key={index}
          className={index >= VOICE.first && index <= VOICE.last ? "data spoken" : "data rest"}
          x={index * BAR.step}
          y={(HEIGHT - height) / 2}
          width={BAR.width}
          height={height}
          rx={BAR.width / 2}
        />
      ))}
    </svg>
  );
}
