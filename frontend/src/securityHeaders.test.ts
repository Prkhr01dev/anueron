import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { SECURITY_HEADERS } from "../vite.config.ts";

test("the preview sends the security headers of the server", () => {
  const server = readFileSync(
    new URL("../../backend/app/core/middleware.py", import.meta.url),
    "utf8",
  );
  const block = /SECURITY_HEADERS = \{([^}]*)\}/.exec(server)?.[1] ?? "";
  const found = [...block.matchAll(/^ +(CSP|"[^"]+"): \(?"([^"]+)"\)?,$/gm)].map(
    ([, name = "", value]) => [
      name === "CSP" ? "Content-Security-Policy" : name.slice(1, -1),
      value,
    ],
  );
  assert.deepEqual(Object.fromEntries(found), SECURITY_HEADERS);
});
