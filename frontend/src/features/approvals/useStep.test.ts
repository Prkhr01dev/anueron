import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClientProvider } from "@tanstack/react-query";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import type { Schemas } from "../../api/client.ts";
import { createQueryClient } from "../../api/queryClient.ts";
import { UserContext } from "../../app/user.ts";
import { changeKey } from "./queries.ts";
import { useStep } from "./useStep.ts";

const USER = {
  id: "u1",
  role: "owner",
  email: "owner@example.test",
  name: null,
  business_name: "Demo",
} as const;
const PROPOSAL = { id: "p1", status: "ready", decision: null } as Schemas["ProposalDetail"];

test("a step cannot be cancelled while it is being sent", async () => {
  const client = createQueryClient();
  const ended: boolean[] = [];
  let cancel = () => {};
  function Case() {
    ({ cancel } = useStep(PROPOSAL, {
      isOld: false,
      onStep: (isOpen) => ended.push(!isOpen),
      onBegin: () => {},
    }));
    return null;
  }
  renderToString(
    createElement(
      QueryClientProvider,
      { client },
      createElement(UserContext, { value: USER }, createElement(Case)),
    ),
  );

  let answer = () => {};
  const sending = client.getMutationCache().build(client, {
    mutationKey: changeKey(PROPOSAL.id),
    mutationFn: () =>
      new Promise<void>((resolve) => {
        answer = resolve;
      }),
  });
  const sent = sending.execute(undefined);
  cancel();
  assert.deepEqual(ended, []);
  await Promise.resolve();
  answer();
  await sent;
  cancel();
  assert.deepEqual(ended, [true]);
  client.clear();
});
