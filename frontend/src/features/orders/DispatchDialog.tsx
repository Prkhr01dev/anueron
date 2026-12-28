import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { isApiError, problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { moveFocus } from "../../app/announce.ts";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { howItLeft, isSaved, leavingFrom, numbersFor, type HowItLeft } from "./dispatch.ts";
import { itemsOf } from "./items.ts";
import { ORDERS_KEY, orderQuery, suggestionsQuery } from "./queries.ts";
import { CheckNotice, isAllBeside, SendButton, useFirstProblem } from "./SendParts.tsx";
import { useOrderCheck } from "./useOrderCheck.ts";

type Order = Schemas["OrderDetail"];

const { orders } = strings;
const { leaving: words } = orders;
const WAYS = (["vehicle", "collected"] as const).map((value) => ({
  value,
  label: words.ways[value],
}));
const LONGEST_NAME = 80;
const LONGEST_NUMBER = 20;

interface DispatchDialogProps {
  /** As it was when the dialog opened: what the person decides on. */
  order: Order;
  /** Takes the focus afterwards, as for `announce`. */
  focusId: string;
  /** Somebody else changed the order first, and nothing was saved. */
  onStale: () => void;
  onClose: () => void;
}

/** Asks how an order leaves, and only then hands it over. Also corrects it later. */
export function DispatchDialog({ order, focusId, onStale, onClose }: DispatchDialogProps) {
  const isLater = order.stage === "handed_over";
  const [typed, setTyped] = useState(() => leavingFrom(order.dispatch));
  /** What the last try had in it, whatever was typed since. */
  const [sent, setSent] = useState<HowItLeft | null>(null);
  const client = useQueryClient();
  const { data: known } = useQuery(suggestionsQuery);
  function finish(saved: Order): void {
    client.setQueryData(orderQuery(saved.id).queryKey, saved);
    void client.invalidateQueries();
    const { contact_name: who } = saved;
    toast(isLater ? words.saved(who) : orders.moved(who, orders.stages.handed_over), focusId);
    onClose();
  }

  function giveWay(): void {
    void client.invalidateQueries({ queryKey: ORDERS_KEY });
    onStale();
    onClose();
    moveFocus(focusId);
  }

  const save = useSubmit({
    send: (how: HowItLeft) =>
      isLater
        ? api("put", "/api/v1/orders/{order_id}/dispatch", {
            path: { order_id: order.id },
            body: { ...how, seen_dispatches: order.dispatches },
          })
        : api("post", "/api/v1/orders/{order_id}/steps", {
            path: { order_id: order.id },
            body: { stage: "handed_over", dispatch: how, seen_steps: order.steps.length },
          }),
    onSuccess: finish,
    onError: async (error) => {
      if (isApiError(error, "stale_version")) giveWay();
      // Taken back meanwhile, or no room for more: only the order can tell.
      else if (isLater && isApiError(error, "conflict")) {
        const now = await client.query({ ...orderQuery(order.id), staleTime: 0 }).catch(() => null);
        if (now && now.stage !== "handed_over") giveWay();
      }
    },
  });
  const check = useOrderCheck(order.id, save.error, (now) => {
    if (now.stage === "handed_over" && sent && isSaved(now.dispatch, sent)) {
      finish(now);
      return true;
    }
    if (now.steps.length === order.steps.length && now.dispatches === order.dispatches) {
      return false;
    }
    giveWay();
    return true;
  });

  const id = useId();
  const prefix = isLater ? "" : "dispatch.";
  const problems = problemsOf(save.error);
  const fields = useFirstProblem(save.error, check.result);
  const isHidden =
    check.isUnknown ||
    check.result === "not_saved" ||
    isAllBeside(
      save.error,
      Object.keys(howItLeft(typed)).map((name) => prefix + name),
    );
  const field = (name: "vehicle" | "vehicle_number" | "driver" | "supervisor") => ({
    value: typed[name],
    onChange: (value: string) => setTyped((before) => ({ ...before, [name]: value })),
    problem: problemOf(problems, prefix + name),
    list: `${id}-${name}`,
    maxLength: LONGEST_NAME,
    autoComplete: "off",
    required: true,
  });
  const vehicles = known?.vehicles ?? [];
  return (
    <Dialog
      title={isLater ? words.titleLater : words.title}
      isBusy={save.isBusy || check.isChecking}
      onClose={onClose}
    >
      <Form
        error={isHidden ? null : save.error}
        onSubmit={() => {
          if (check.isUnknown) return;
          setSent(howItLeft(typed));
          save.submit(howItLeft(typed));
        }}
      >
        <CheckNotice check={check} />
        <p className="muted wraps">
          <PlainText text={words.which(order.contact_name, itemsOf(order))} />
        </p>
        <Segmented
          label={words.way}
          options={WAYS}
          value={typed.way}
          onChange={(way) => setTyped((before) => ({ ...before, way }))}
        />
        <div className="field-group wide-fields" ref={fields}>
          {typed.way === "vehicle" && (
            <>
              <div className="field-row">
                <TextField label={words.vehicle} hint={words.vehicleHint} {...field("vehicle")} />
                <TextField
                  label={words.number}
                  hint={words.numberHint}
                  {...field("vehicle_number")}
                  maxLength={LONGEST_NUMBER}
                  autoCapitalize="characters"
                />
              </div>
              <TextField label={words.driver} {...field("driver")} />
            </>
          )}
          <TextField
            label={words.supervisor}
            hint={words.supervisorHint}
            {...field("supervisor")}
          />
        </div>
        <Choices id={`${id}-vehicle`} values={vehicles.map(({ vehicle }) => vehicle)} />
        <datalist id={`${id}-vehicle_number`}>
          {numbersFor(typed.vehicle, vehicles).map(({ vehicle, vehicle_number: number }) => (
            <option key={`${vehicle} ${number}`} value={number} label={vehicle} />
          ))}
        </datalist>
        <Choices id={`${id}-driver`} values={known?.drivers ?? []} />
        <Choices id={`${id}-supervisor`} values={known?.supervisors ?? []} />
        <div className="actions">
          <Button isBusy={save.isBusy || check.isChecking} onClick={onClose}>
            {strings.common.cancel}
          </Button>
          <SendButton
            label={isLater ? words.save : orders.mark.handed_over}
            busyLabel={words.saving}
            isBusy={save.isBusy}
            check={check}
          />
        </div>
      </Form>
    </Dialog>
  );
}

function Choices({ id, values }: { id: string; values: readonly string[] }) {
  return (
    <datalist id={id}>
      {[...new Set(values)].map((value) => (
        <option key={value} value={value} />
      ))}
    </datalist>
  );
}
