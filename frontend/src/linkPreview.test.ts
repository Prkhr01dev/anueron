import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const top = new URL("../../", import.meta.url);
const pages = [
  ["frontend/index.html", "frontend/public", "anueron-app.amplify.app"],
  ...["index", "about", "contact", "privacy", "terms"].map((page) => [
    `design/landing/${page}.html`,
    "design/landing",
    "anueron.amplify.app",
  ]),
] as [string, string, string][];

for (const [page, folder, host] of pages)
  test(`a link to ${page} shows a title, a text and a picture`, () => {
    const html = readFileSync(new URL(page, top), "utf8");
    const tag = (name: string) =>
      new RegExp(`<meta\\s+(?:property|name)="${name}"\\s+content="([^"]+)"`).exec(html)?.[1];
    assert.ok(tag("og:title"));
    assert.ok(tag("og:description"));
    assert.equal(tag("twitter:card"), "summary_large_image");
    assert.equal(tag("og:image"), `https://${host}/preview.png`);
    const picture = readFileSync(new URL(`${folder}/preview.png`, top));
    // WhatsApp leaves out larger ones.
    assert.ok(picture.length < 300_000);
    const size = [picture.readUInt32BE(16), picture.readUInt32BE(20)].map(String);
    assert.deepEqual([tag("og:image:width"), tag("og:image:height")], size);
  });
