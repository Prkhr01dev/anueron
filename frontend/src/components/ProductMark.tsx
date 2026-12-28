import { firstLetter } from "./initials.ts";
import { Icon } from "./Icon.tsx";
import { PlainText } from "./PlainText.tsx";

/** Square, for a product. Its name always stands beside it. */
export function ProductMark({ name }: { name: string }) {
  const letter = firstLetter(name);
  return (
    <span className="product-mark" aria-hidden="true">
      {letter ? <PlainText text={letter} /> : <Icon name="products" look="small" />}
    </span>
  );
}
