import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { products } = strings;

export function StockTag({ available }: { available: number }) {
  return available > 0 ? (
    <Tag icon="check" text={products.inStock} />
  ) : (
    <Tag tone="danger" text={products.outOfStock} />
  );
}
