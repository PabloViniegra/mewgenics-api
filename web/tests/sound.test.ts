import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { copy } from "../src/scripts/copy.ts";
import { meow, meowSamples, soundButton, soundOn } from "../src/scripts/sound.ts";

let plays = 0;
let broken = false;
let state = "running";
let stored = new Map<string, string>();

class FakeAudioContext {
  get state() {
    return state;
  }
  async resume() {
    state = "running";
  }
  destination = {};
  constructor() {
    if (broken) throw new Error("no audio device");
  }
  createBuffer() {
    return { copyToChannel() {} };
  }
  createGain() {
    return { gain: { value: 1 }, connect() {} };
  }
  createBufferSource() {
    return { buffer: null, connect: (next: unknown) => next, start: () => plays++, stop() {} };
  }
}

const written: string[] = [];
const define = (name: string, value: unknown) =>
  Object.defineProperty(globalThis, name, { configurable: true, writable: true, value });

define("AudioContext", FakeAudioContext);
define("navigator", { clipboard: { writeText: async (text: string) => written.push(text) } });
define("document", { getElementById: () => null });
define("window", new EventTarget());

const storage = {
  getItem: (key: string) => stored.get(key) ?? null,
  setItem: (key: string, value: string) => stored.set(key, value),
};

beforeEach(() => {
  plays = 0;
  stored = new Map();
  written.length = 0;
  define("localStorage", storage);
});

function element(textContent = "") {
  return Object.assign(new EventTarget(), { textContent, ariaPressed: null }) as unknown as HTMLElement;
}

const click = (button: HTMLElement) => button.dispatchEvent(new Event("click"));

// First, because the page keeps its audio context once it has one.
test("a browser without audio still copies", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const warn = t.mock.method(console, "warn", () => {});
  broken = true;
  const button = element("Copy");
  await copy(button, element("curl"));
  broken = false;
  assert.deepEqual([written, button.textContent, plays], [["curl"], "Copied", 0]);
  assert.equal(warn.mock.callCount(), 1);
});

test("copying meows, and copies the text", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const button = element("Copy");
  await copy(button, element(" curl https://example.com "));
  assert.deepEqual([written, button.textContent, plays], [["curl https://example.com"], "Copied", 1]);
});

test("a phone that suspended the sound gets it back", async () => {
  state = "suspended";
  await meow();
  assert.deepEqual([state, plays], ["running", 1]);
});

test("the button turns the meow off for the copies and on again", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const button = element();
  soundButton(button);
  assert.equal(button.ariaPressed, "true");

  click(button);
  await copy(element("Copy"), element("curl"));
  assert.deepEqual([button.ariaPressed, stored.get("meow"), plays], ["false", "off", 0]);
  assert.deepEqual(written, ["curl"]);

  click(button);
  assert.deepEqual([button.ariaPressed, stored.get("meow"), plays], ["true", "on", 1]);
});

test("the button shows the choice of another page", () => {
  stored.set("meow", "off");
  const button = element();
  soundButton(button);
  assert.equal(button.ariaPressed, "false");
  stored.set("meow", "on");
  window.dispatchEvent(new Event("pageshow"));
  assert.equal(button.ariaPressed, "true");
});

test("without storage the choice lasts as long as the page", async (t) => {
  t.mock.method(console, "warn", () => {});
  const refuse = () => {
    throw new Error("denied");
  };
  define("localStorage", { getItem: refuse, setItem: refuse });
  const button = element();
  soundButton(button);
  click(button);
  await meow();
  assert.deepEqual([soundOn(), plays], [false, 0]);
  click(button);
  assert.equal(soundOn(), true);
});

test("the meow is short, starts and ends in silence and never clips", () => {
  const samples = meowSamples();
  assert.ok(samples.length / 22050 < 1);
  assert.equal(Math.abs(samples[0]!), 0);
  assert.equal(Math.abs(samples.at(-1)!), 0);
  const peak = samples.reduce((most, sample) => Math.max(most, Math.abs(sample)), 0);
  assert.ok(peak > 0.99 && peak <= 1);
});
