import assert from "node:assert/strict";
import { test } from "node:test";
import { waitText } from "../src/scripts/wait.ts";

const cases: [string | null, string][] = [
  [null, "1 min"],
  ["12", "1 min"],
  ["61", "2 min"],
  ["3540", "59 min"],
  ["3600", "1 h"],
  ["61000", "17 h"],
];

for (const [header, text] of cases) {
  test(`Retry-After ${header} is ${text}`, () => assert.equal(waitText(header), text));
}
