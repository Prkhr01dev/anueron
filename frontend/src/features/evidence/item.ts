import { isJsonObject, type Json } from "../../json.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";

const text = strings.evidence.item;
/** Its ID and unit factor are for the server. Any other part means that it is not such an item. */
const PARTS = new Set(["name", "item", "quantity", "unit", "item_id", "factor"]);

interface ItemWords {
  /** "4 pieces of Soap bar", with nothing that the value does not hold. */
  title: string;
  /** What the caller called it, where that is not its name in the catalogue. */
  heard: string | null;
}

/** An amount of something, known by its form and not by the business. Null for any other value. */
export function itemWords(value: Json): ItemWords | null {
  if (!isJsonObject(value) || !("item" in value || "name" in value)) return null;
  if (Object.keys(value).some((key) => !PARTS.has(key))) return null;
  const { quantity = null } = value;
  if (quantity !== null && typeof quantity !== "number") return null;
  const item = wordsIn(value.item);
  const name = wordsIn(value.name);
  const unit = wordsIn(value.unit);
  const what = item ?? name;
  const isOther = name?.toLowerCase() !== what?.toLowerCase();
  return {
    title:
      quantity === null
        ? text.unclearAmount(what ?? text.unclear.first)
        : text.amount(
            unit ? `${quantity} ${unitOf(quantity, unit)}` : String(quantity),
            what ?? text.unclear.inside,
          ),
    heard: isOther ? name : null,
  };
}

function wordsIn(value: Json | undefined): string | null {
  return typeof value === "string" && value.trim() ? value : null;
}
