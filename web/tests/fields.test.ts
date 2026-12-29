import assert from "node:assert/strict";
import { test } from "node:test";
import { describe, type Schema } from "../src/data/fields.ts";

function typeOf(schema: Schema) {
  const [field] = describe({ properties: { it: { description: "It.", ...schema } } }).record;
  return field && [field.type, field.list, field.nullable, field.object];
}

test("each kind of field keeps its type", () => {
  const ref = { $ref: "#/$defs/Quantity" };
  const kind = { type: "string", enum: ["active", "passive"] };
  assert.deepEqual(typeOf({ type: "integer" }), ["integer", false, false, false]);
  assert.deepEqual(typeOf({ anyOf: [ref, { type: "null" }] }), ["Quantity", false, true, true]);
  assert.deepEqual(typeOf({ type: "array", items: ref }), ["Quantity", true, false, true]);
  assert.deepEqual(typeOf(kind), ['"active" | "passive"', false, false, false]);
});

test("the objects inside a record are described too", () => {
  const text = { type: "string", description: "Text." };
  const { objects } = describe({ $defs: { Quantity: { properties: { text } } } });
  assert.equal(objects[0]?.name, "Quantity");
  assert.equal(objects[0]?.fields[0]?.meaning, "Text.");
});

test("a field that cannot be described stops the build", () => {
  assert.throws(() => typeOf({ anyOf: [{ type: "string" }, { type: "integer" }] }), /field it/);
  assert.throws(() => describe({ properties: { it: { type: "string" } } }), /field it/);
});
