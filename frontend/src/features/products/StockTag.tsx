import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { products } = strings;

interface StockTagProps {
  available: number;
  /** At the pace of the last days it will soon be used up. */
  runsOut?: boolean;
}

export function StockTag({ available, runsOut = false }: StockTagProps) {
  if (available === 0) return <Tag tone="danger" text={products.outOfStock} />;
  if (runsOut) return <Tag tone="attention" text={products.runsOut} />;
  return <Tag icon="check" text={products.inStock} />;
}
