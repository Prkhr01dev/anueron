import { strings } from "../strings/index.ts";

/** Grey lines where the text will be, so that nothing jumps when it comes. */
export function Bones({ lines = 5 }: { lines?: number }) {
  return (
    <div className="bones" role="status">
      <span className="visually-hidden">{strings.common.loading}</span>
      {Array.from({ length: lines }, (_, index) => (
        <i key={index} />
      ))}
    </div>
  );
}
