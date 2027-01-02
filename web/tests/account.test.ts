import assert from "node:assert/strict";
import { test } from "node:test";

type FakeElement = EventTarget & { hidden: boolean; dataset: Record<string, string>; focused: number };

function fakeElement(view = ""): FakeElement {
  return Object.assign(new EventTarget(), {
    hidden: view !== "" && view !== "loading",
    dataset: view ? { view } : {},
    textContent: "",
    childElementCount: 0,
    focused: 0,
    replaceChildren() {},
    focus() {
      this.focused++;
    },
  });
}

/** The part of an element that the desk uses: one stand-in for each selector. */
class Desk {
  dataset = {};
  views = ["loading", "failed", "no-accounts", "signed-out", "signed-in"].map(fakeElement);
  parts = new Map<string, FakeElement>();
  querySelector(selector: string) {
    if (!this.parts.has(selector)) this.parts.set(selector, fakeElement());
    return this.parts.get(selector);
  }
  querySelectorAll(selector: string) {
    return selector === "[data-view]" ? this.views : [];
  }
  get shown() {
    return this.views.filter(({ hidden }) => !hidden).map(({ dataset }) => dataset["view"]);
  }
}

let AccountDesk!: new () => Desk & { connectedCallback(): void };
const answers: ((response: Response | Error) => void)[] = [];
Object.assign(globalThis, {
  HTMLElement: Desk,
  customElements: { define: (_: string, element: typeof AccountDesk) => (AccountDesk = element) },
  location: { href: "https://example.com/account" },
  sessionStorage: { getItem: () => null, removeItem() {} },
  fetch: () =>
    new Promise((resolve, reject) =>
      answers.push((answer) => (answer instanceof Error ? reject(answer) : resolve(answer))),
    ),
});
await import("../src/scripts/account.ts");

const settle = () => new Promise((resolve) => setImmediate(resolve));

async function answer(response: Response | Error) {
  answers.shift()!(response);
  await settle();
}

const cases: [string, () => Response, string][] = [
  ["an account", () => Response.json({ name: "Ana", keys: [] }), "signed-in"],
  ["no session", () => new Response(null, { status: 401 }), "signed-out"],
  ["no accounts", () => new Response(null, { status: 404 }), "no-accounts"],
  ["a body that is not JSON", () => new Response("<html>"), "failed"],
  ["an error", () => new Response(null, { status: 503 }), "failed"],
];

for (const [name, response, view] of cases) {
  test(`the desk is loading until the API answers with ${name}`, async (t) => {
    t.mock.method(console, "error", () => {});
    const desk = new AccountDesk();
    desk.connectedCallback();
    await settle();
    assert.deepEqual(desk.shown, ["loading"]);
    await answer(response());
    assert.deepEqual(desk.shown, [view]);
  });
}

test("trying again shows the loading state and then moves the focus to the result", async (t) => {
  t.mock.method(console, "error", () => {});
  const desk = new AccountDesk();
  desk.connectedCallback();
  await answer(new Error("offline"));
  assert.deepEqual(desk.shown, ["failed"]);

  desk.querySelector("[data-retry]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(desk.shown, ["loading"]);
  await answer(new Error("offline"));
  assert.deepEqual(desk.shown, ["failed"]);
  assert.equal(desk.querySelector("[data-view]:not([hidden]) [data-landing]")!.focused, 1);
});

for (const [action, status, signedOut] of [
  ["log-out", 204, true],
  ["delete", 204, true],
  ["delete", 404, false],
  ["log-out", 401, true],
  ["load", 401, true],
] as const) {
  test(`${action} ${status} leaves the key only if still signed in`, async (t) => {
    const storage = new Map([["api-key", "dummy"]]);
    t.mock.method(sessionStorage, "removeItem", (name: string) => storage.delete(name));
    const desk = new AccountDesk();
    desk.connectedCallback();
    if (action !== "load") {
      await answer(Response.json({ name: "Ana", keys: [] }));
      const dialog = Object.assign(desk.querySelector("dialog")!, { showModal() {}, returnValue: "" });
      desk.querySelector(`[data-${action}]`)!.dispatchEvent(new Event("click"));
      if (action === "delete") {
        dialog.returnValue = "yes";
        dialog.dispatchEvent(new Event("close"));
        await settle();
      }
    }
    await answer(new Response(null, { status }));
    assert.deepEqual(desk.shown, [signedOut ? "signed-out" : "signed-in"]);
    assert.equal(storage.has("api-key"), !signedOut);
  });
}

test("a key created while logging out does not reach the page", async () => {
  const desk = new AccountDesk();
  desk.connectedCallback();
  await answer(Response.json({ name: "Ana", keys: [] }));
  desk.querySelector("[data-create]")!.dispatchEvent(new Event("submit"));
  const created = answers.shift()!;
  desk.querySelector("[data-log-out]")!.dispatchEvent(new Event("click"));
  await answer(new Response(null, { status: 204 }));
  assert.deepEqual(desk.shown, ["signed-out"]);

  const key = { id: "k", name: "bot", hint: "wxyz", created_at: "2026-12-28T10:00:00Z", key: "whole-key" };
  created(Response.json(key, { status: 201 }));
  await settle();
  assert.equal((desk.querySelector("[data-key]") as unknown as HTMLElement).textContent, "");
});
