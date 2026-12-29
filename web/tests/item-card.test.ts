import assert from "node:assert/strict";
import { test } from "node:test";
import { itemCard } from "../src/scripts/item-card.ts";

const necklace = {
  name: "Barbed Necklace",
  slot: "neck",
  rarity: "common",
  description: "+1 Damage, +1 Thorns, -1 max HP.",
  wiki_url: "https://mewgenics.wiki.gg/wiki/Barbed_Necklace",
  uses: null,
  damage: null,
  sets: [{ name: "Barbed" }],
  status_effects: [{ name: "Thorns", quantity: { text: "1" } }, { name: "Metal", quantity: null }],
};

test("a list and a record of items give the same card", () => {
  const card = itemCard("/v1/items?slot=neck&limit=1", { data: [necklace] });
  assert.equal(card?.kind, "neck · common");
  assert.deepEqual(card?.facts, ["Thorns 1", "Metal", "Set: Barbed"]);
  assert.deepEqual(itemCard("/v1/items/barbed-necklace", necklace), card);
});

test("the card leaves out what the wiki does not say", () => {
  const item = { ...necklace, slot: null, description: null, sets: [], status_effects: [], damage: { text: "0" }, uses: { text: "∞" } };
  const card = itemCard("/v1/items", { data: [item] });
  assert.deepEqual([card?.kind, card?.description, card?.facts], ["common", "", ["Damage: 0", "Uses: ∞"]]);
});

test("only a response with an item has a card", () => {
  assert.equal(itemCard("/v1/items", { data: [] }), undefined);
  assert.equal(itemCard("/v1/items/cat", { error: { message: "Not found", details: [] } }), undefined);
  assert.equal(itemCard("/v1/items", { message: "upstream" }), undefined);
  assert.equal(itemCard("/v1/items", undefined), undefined);
  assert.equal(itemCard("/v1/item-sets?limit=1", { data: [necklace] }), undefined);
});
