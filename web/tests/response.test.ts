import assert from "node:assert/strict";
import { test } from "node:test";
import { idsProblem, splitIds } from "../src/scripts/filter-values.ts";
import { readJson, summary } from "../src/scripts/response.ts";

test("the heading of a list counts its matches", () => {
  const list = (total: number) => ({ data: [], pagination: { total, limit: 1, offset: 0 } });
  assert.equal(summary("Example response", list(1189)), "Example response, 1,189 matches");
  assert.equal(summary("Response 200", list(1), "59"), "Response 200, 1 match, 59 requests left this minute");
});

test("the heading of a record or an error has no matches", () => {
  assert.equal(summary("Response 200", { id: "mage" }), "Response 200");
  assert.equal(summary("Response 502", undefined), "Response 502");
});

test("a response that is not JSON is told apart from a lost connection", async (context) => {
  context.mock.method(console, "error", () => {});
  assert.equal(await readJson(new Response("<h1>Bad gateway</h1>")), undefined);
  const lost = new ReadableStream({ start: (stream) => stream.error(new TypeError("network error")) });
  await assert.rejects(readJson(new Response(lost)), TypeError);
});

test("only the ids that are not suggested are a problem", () => {
  const suggested = new Set(["thorns", "bleed"]);
  assert.deepEqual(splitIds(" thorns, bleed,, "), ["thorns", "bleed"]);
  assert.equal(idsProblem("thorns, bleed", suggested), "");
  assert.match(idsProblem("thorns, blead", suggested), /^No record has blead here/);
});
