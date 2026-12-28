import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { PRODUCTS_KEY } from "./queries.ts";

type Product = Schemas["ProductDetail"];

const { price: words } = strings.products;

interface PriceProps {
  product: Product;
  /** The product as the server now has it. */
  onSaved: (product: Product) => void;
}

/** What one costs. Everybody sees it, and only an owner changes it. The server reads the amount. */
export function Price({ product, onSaved }: PriceProps) {
  const { id, name, unit, price_paise: paise } = product;
  const isOwner = useUser().role === "owner";
  const [typed, setTyped] = useState<string | null>(null);
  const [result, setResult] = useState("");
  const price = typed ?? (paise === null ? "" : inField(paise));
  const client = useQueryClient();
  const save = useSubmit({
    send: () =>
      api("put", "/api/v1/products/{product_id}/price", {
        path: { product_id: id },
        body: { price: price.trim() || null, seen_price_paise: paise },
      }),
    onSuccess: (changed) => {
      setTyped(null);
      onSaved(changed);
      setResult(words.saved(name));
      return client.invalidateQueries({ queryKey: PRODUCTS_KEY });
    },
  });
  return (
    <>
      <p>{paise === null ? words.none : words.each(formatPaise(paise), unit)}</p>
      {isOwner && (
        <Form
          error={save.error}
          onSubmit={() => {
            setResult("");
            save.submit();
          }}
        >
          <TextField
            label={words.label(unit)}
            hint={words.hint}
            inputMode="decimal"
            maxLength={20}
            autoComplete="off"
            value={price}
            onChange={setTyped}
          />
          <div className="actions">
            <Button type="submit" isBusy={save.isBusy}>
              {words.save}
            </Button>
            <SavedNote text={result} />
          </div>
        </Form>
      )}
    </>
  );
}

/** ₹450 as 450, and ₹12.50 as 12.50: never 12.5. */
function inField(paise: number): string {
  return (paise / 100).toFixed(paise % 100 ? 2 : 0);
}
