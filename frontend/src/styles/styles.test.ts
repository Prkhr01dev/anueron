import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { join, normalize } from "node:path";
import { test } from "node:test";

const HERE = import.meta.dirname;
const SRC = join(HERE, "..");

const sheets = new Map(
  globSync("*.css", { cwd: HERE }).map((name) => [
    name,
    readFileSync(join(HERE, name), "utf8").replace(/\/\*[^]*?\*\//g, ""),
  ]),
);
const screens = new Map(
  globSync("**/*.tsx", { cwd: SRC }).map((name) => [name, readFileSync(join(SRC, name), "utf8")]),
);
const css = [...sheets.values()].join("\n");

function found(pattern: RegExp, text: string): string[] {
  return [...text.matchAll(pattern)].map(([, first = ""]) => first);
}

test("raw colours are only in tokens.css", () => {
  const raw = [...sheets]
    .filter(([name]) => name !== "tokens.css")
    .flatMap(([name, text]) =>
      found(/(#[\da-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\))/gi, text).map((each) => `${name}: ${each}`),
    );
  assert.deepEqual(raw, []);
});

test("every variable that a sheet uses is defined, and every token is used", () => {
  const setInCode = [...screens.values()].flatMap((text) => found(/"(--[\w-]+)":/g, text));
  const defined = new Set([...found(/(--[\w-]+)\s*:/g, css), ...setInCode]);
  const used = new Set(found(/var\((--[\w-]+)/g, css));
  assert.deepEqual(
    [...used].filter((name) => !defined.has(name)),
    [],
  );
  const tokens = found(/(--[\w-]+)\s*:/g, sheets.get("tokens.css") ?? "");
  assert.deepEqual(
    tokens.filter((name) => !used.has(name)),
    [],
  );
});

// Tailwind reads only the files that index.css names. In any other, its classes do nothing.
test("a class outside the files that Tailwind reads is in one of our sheets", () => {
  const sources = found(/@source "([^"]+)"/g, sheets.get("index.css") ?? "");
  const read = new Set(sources.flatMap((source) => globSync(normalize(join(HERE, source)))));
  const known = new Set(found(/\.([a-z][\w-]*)/gi, css));
  const unknown = [...screens]
    .filter(([name]) => !read.has(join(SRC, name)))
    .flatMap(([name, text]) =>
      found(/className="([^"]*)"/g, text)
        .flatMap((classes) => classes.split(/\s+/))
        .filter((each) => each && !known.has(each))
        .map((each) => `${name}: ${each}`),
    );
  assert.deepEqual(unknown, []);
});
