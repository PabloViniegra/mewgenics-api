import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { test } from "node:test";
import { curl, keepKey, liveRequest } from "../src/scripts/request.ts";

const ORIGIN = "https://api.example";

test("the public website sends nothing when the key is blank", (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response());
  const signal = new AbortController().signal;
  assert.equal(liveRequest("/v1/items", "", true, signal), undefined);
  assert.equal(fetch.mock.callCount(), 0);
});

test("a local copy can run without a key, and a public request sends its key", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response());
  const signal = new AbortController().signal;
  await liveRequest("/v1/items", "", false, signal);
  await liveRequest("/v1/items", "test-key", true, signal);
  assert.deepEqual(fetch.mock.calls.map(({ arguments: args }) => args), [
    ["/v1/items", { headers: {}, signal }],
    ["/v1/items", { headers: { "X-API-Key": "test-key" }, signal }],
  ]);
});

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

test("returning to a cached page masks the current key and clears a signed-out key", () => {
  const page = new EventTarget();
  let stored: string | null = "first";
  Object.assign(globalThis, { window: page, sessionStorage: { getItem: () => stored } });
  const key = Object.assign(new EventTarget(), { type: "password", value: "" });
  const reveal = Object.assign(new EventTarget(), { textContent: "Show key" });
  keepKey(key, reveal);
  reveal.dispatchEvent(new Event("click"));
  assert.equal(key.type, "text");
  assert.equal(key.value, "first");

  const back = () => page.dispatchEvent(Object.assign(new Event("pageshow"), { persisted: true }));
  stored = "second";
  back();
  assert.equal(key.value, "second");
  assert.equal(key.type, "password");
  assert.equal(reveal.textContent, "Show key");

  stored = null;
  back();
  assert.equal(key.value, "");
});
