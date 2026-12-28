import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { test } from "node:test";
import { curl } from "../src/scripts/request.ts";

const ORIGIN = "https://api.example";

/** The arguments that curl gets when a shell runs the command. */
function run(target: string): string[] {
  const script = `KEY=secret; curl() { printf '%s\\0' "$@"; }\n${curl(ORIGIN, target)}`;
  return execFileSync("sh", ["-c", script], { encoding: "utf8" }).split("\0").slice(0, -1);
}

test("a path without parameters is a plain request", () => {
  assert.deepEqual(run("/v1/classes/mage"), [`${ORIGIN}/v1/classes/mage`, "-H", "X-API-Key: secret"]);
});

test("each parameter goes in the query, repeated ones too", () => {
  assert.deepEqual(run("/v1/items?slot=neck&slot=very-rare&limit=1"), [
    ...["-G", `${ORIGIN}/v1/items`],
    ...["-d", "slot=neck", "-d", "slot=very-rare", "-d", "limit=1"],
    ...["-H", "X-API-Key: secret"],
  ]);
});

for (const text of ["it's", "$(id) `id` $KEY", 'a "b" \\ c', "a&b=c;d|e", "'; echo hacked; '", "Fötus"]) {
  test(`the shell leaves ${text} as it is`, () => {
    const target = `/v1/items?${new URLSearchParams({ q: text })}`;
    assert.deepEqual(run(target).slice(2, 4), ["--data-urlencode", `q=${text}`]);
  });
}
