const WIDTH = 72;
const HEIGHT = 8;

interface StockBarProps {
  before: number;
  after: number;
}

/** The whole bar is the larger amount. The pale end is what goes away, or what is added. */
export function StockBar({ before, after }: StockBarProps) {
  const most = Math.max(before, after, 1);
  const kept = (Math.min(before, after) / most) * WIDTH;
  const start = Math.min(kept > 0 ? kept + 2 : 0, WIDTH - 3);
  return (
    <svg
      className="stock-bar"
      viewBox={`0 0 ${String(WIDTH)} ${String(HEIGHT)}`}
      width={WIDTH}
      height={HEIGHT}
      aria-hidden="true"
    >
      <rect
        className="kept"
        width={before === after ? WIDTH : Math.min(kept, start)}
        height={HEIGHT}
        rx="2"
      />
      {before !== after && (
        <rect className="moved" x={start} width={WIDTH - start} height={HEIGHT} rx="2" />
      )}
    </svg>
  );
}
