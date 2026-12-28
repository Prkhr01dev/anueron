import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

/** Any other quantity says enough by itself. */
export function NoneLeft() {
  return <Tag tone="danger" text={strings.products.noneLeft} />;
}
