import assert from "node:assert/strict";
import { test } from "node:test";
import { requestReturn, searchFor, targetFrom } from "../src/scripts/page-address.ts";

const ITEMS = "/v1/items";
const INITIAL = "/v1/items?slot=neck&limit=1";
const FILTERS = ["q", "slot", "limit"];

for (const target of ["/v1/items?slot=head&slot=neck&limit=5", "/v1/items?q=it%27s+%26", ITEMS]) {
  test(`${target} opens again from the address`, () => {
    const search = searchFor(target, ITEMS, INITIAL);
    assert.equal(targetFrom(search, ITEMS, FILTERS, []), target);
  });
}

test("the first request of a page leaves its address clean", () => {
  assert.equal(searchFor(INITIAL, ITEMS, INITIAL), "");
  assert.equal(targetFrom("", ITEMS, FILTERS, []), undefined);
});

test("a pocket that asks for another path goes by its name", () => {
  const pockets = ["/v1/classes/mage", "/v1/classes/druid"];
  const search = searchFor("/v1/classes/druid", "/v1/classes", "/v1/classes/mage");
  assert.equal(search, "?pocket=druid");
  assert.equal(targetFrom(search, "/v1/classes", FILTERS, pockets), "/v1/classes/druid");
  assert.equal(targetFrom("?pocket=dog", "/v1/classes", FILTERS, pockets), undefined);
});

test("a page without filters keeps its pocket", () => {
  const pockets = ["/v1/abilities?limit=1", "/v1/items?limit=1"];
  const search = searchFor("/v1/items?limit=1", undefined, "/v1/abilities?limit=1");
  assert.equal(targetFrom(search, undefined, [], pockets), "/v1/items?limit=1");
});

test("parameters of others do not change the request", () => {
  assert.equal(targetFrom("?utm_source=forum", ITEMS, FILTERS, []), undefined);
  assert.equal(targetFrom("?utm_source=forum&slot=head", ITEMS, FILTERS, []), "/v1/items?slot=head");
});

test("returning from key creation preserves the reference page and filters", () => {
  const origin = "https://api.example";
  assert.equal(
    requestReturn("/items/?q=rifle&slot=weapon#filters", origin, ["/", "/items"]),
    "/items/?q=rifle&slot=weapon#request",
  );
  for (const address of ["//[", "//elsewhere.example/items", "/\\elsewhere.example/items", "/auth/logout"]) {
    assert.equal(requestReturn(address, origin, ["/", "/items"]), undefined);
  }
});
