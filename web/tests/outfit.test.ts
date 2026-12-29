import assert from "node:assert/strict";
import { test } from "node:test";
import { wornLines } from "../src/data/cat-lines.ts";
import { resources } from "../src/drawings/resources.ts";
import { hanging, worn } from "../src/drawings/worn.ts";
import { outfit } from "../src/scripts/outfit.ts";

test("an item gives its slot", () => {
  assert.equal(outfit("/v1/items?limit=1", { data: [{ name: "Barbed Necklace", slot: "neck" }] }), "neck");
  assert.equal(outfit("/v1/items/barbed-necklace", { name: "Barbed Necklace", slot: "neck" }), "neck");
  assert.equal(outfit("/v1/items", { data: [{ name: "Barbed Necklace", slot: null }] }), null);
});

test("any other record gives its resource", () => {
  assert.equal(outfit("/v1/item-sets?limit=1", { data: [{ name: "Barbed" }] }), "item-sets");
  assert.equal(outfit("/v1/classes/fighter", { name: "Fighter" }), "classes");
});

test("a response without records gives nothing", () => {
  assert.equal(outfit("/v1/enemies", { data: [] }), null);
  assert.equal(outfit("/v1/enemies/cat", { error: { message: "Not found", details: [] } }), null);
  assert.equal(outfit("/v1/enemies", undefined), null);
});

test("each resource but the items has a drawing and a line", () => {
  const drawn = Object.keys({ ...worn, ...hanging });
  for (const resource of Object.keys(resources).filter((name) => name !== "items")) {
    assert.ok(drawn.includes(resource), resource);
    assert.ok(wornLines[resource], resource);
  }
});
