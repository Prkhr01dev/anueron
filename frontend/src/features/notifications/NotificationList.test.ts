import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer, type ViteDevServer } from "vite";
import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

type Message = Schemas["NotificationDetail"];

const { statuses, explanations } = strings.notifications;

// Node cannot read TSX, so Vite does, as it does for the app. It opens no port.
let vite: ViteDevServer;
let show: (notifications: Message[]) => string;

before(async () => {
  vite = await createServer({
    appType: "custom",
    logLevel: "error",
    optimizeDeps: { noDiscovery: true },
    server: { middlewareMode: true, ws: false, watch: null },
  });
  const { NotificationList } = (await vite.ssrLoadModule(
    "/src/features/notifications/NotificationList.tsx",
  )) as typeof import("./NotificationList.tsx");
  show = (notifications) =>
    renderToStaticMarkup(createElement(NotificationList, { notifications }));
});

after(() => vite.close());

function message(status: Message["status"], reason: string | null = null): Message {
  return {
    id: status,
    recipient: "contact",
    recipient_name: "Asha Stores",
    template: "order_confirmed",
    status,
    reason,
    text: "Items: Washing powder 1 kg × 12 packet.",
    created_at: "2026-12-29T06:00:00Z",
  };
}

test("an order says of each message whether it was sent, delivered or failed", () => {
  const words = { sent: "Sent", delivered: "Delivered", failed: "Not delivered" } as const;
  for (const status of ["sent", "delivered", "failed"] as const) {
    const shown = show([message(status, status === "failed" ? "whatsapp_131026" : null)]);
    assert.ok(shown.includes(`>${words[status]}<`), shown);
    assert.ok(shown.includes("Asha Stores"));
    assert.ok(shown.includes("× 12 packet"));
    assert.ok(!shown.includes(statuses.preview));
    assert.equal(shown.includes("whatsapp_131026"), status === "failed");
  }
});

test("a message that only would have been sent is marked as a preview", () => {
  const shown = show([message("preview")]);
  assert.ok(shown.includes(`>${statuses.preview}<`), shown);
  assert.ok(explanations.preview && shown.includes(explanations.preview));
  assert.ok(shown.includes("× 12 packet"));
});
