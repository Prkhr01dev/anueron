import assert from "node:assert/strict";
import { test } from "node:test";
import { strings } from "../strings/index.ts";
import { initialsOf, isUnnamed } from "./initials.ts";

test("a person is shown by the first letters of their name", () => {
  assert.equal(initialsOf("Asha Stores"), "AS");
  assert.equal(initialsOf("  asha   devi  sharma "), "AS");
  assert.equal(initialsOf("X"), "X");
  assert.equal(initialsOf("(new) Ravi"), "NR");
});

test("an email stands for whoever has no name", () => {
  assert.equal(initialsOf("ravi.k@example.test"), "R");
  assert.equal(initialsOf("123@example.test"), "");
});

test("a Hindi name keeps the marks of its first letter", () => {
  assert.equal(initialsOf("शर्मा किराना"), "श");
  assert.equal(initialsOf("किरण"), "कि");
});

test("only the server's words for a number are no name", () => {
  assert.equal(isUnnamed(null), true);
  assert.equal(isUnnamed("Number ending 1574"), true);
  assert.equal(isUnnamed(strings.contacts.phone("0141")), true);
  assert.equal(isUnnamed("Number ending 1574 Stores"), false);
  assert.equal(isUnnamed("Meera Textiles"), false);
});
