import { NOTHING, SILENCE, STRANGER, TIRED, wornLines } from "../data/cat-lines";
import { copy } from "./copy";
import { idsProblem, numberProblem, splitIds } from "./filter-values";
import { itemCard } from "./item-card";
import { outfit } from "./outfit";
import { searchFor, targetFrom } from "./page-address";
import { curl, liveRequest } from "./request";
import { readJson, summary } from "./response";
import { waitText } from "./wait";

const KEY = "api-key";
/** Milliseconds that the cat stays down at least. With a fast answer the gesture would not be seen. */
const DUCK = 400;
/** Milliseconds that the cat takes to hide, as in `Cat.module.css`. */
const HIDE = 200;

interface ErrorBody {
  error?: { message: string; details: { field: string; message: string }[] };
}

function suggested(list: HTMLDataListElement): Set<string> {
  return new Set([...list.options].map((option) => option.value));
}

/** What is wrong with the value of a filter, or nothing. */
function problemOf(control: HTMLInputElement): string {
  if (control.list) return idsProblem(control.value, suggested(control.list));
  return control.validity.valid ? "" : numberProblem(control.min, control.max);
}

/** Say what is wrong with a filter next to it. */
function mark(control: HTMLInputElement) {
  const error = document.getElementById(`${control.id}-error`);
  if (!error) return;
  error.textContent = problemOf(control);
  control.ariaInvalid = error.textContent ? "true" : null;
}

/** The request that the validated filters describe. */
function read(builder: HTMLFormElement): string {
  const query = new URLSearchParams();
  for (const [name, value] of new FormData(builder)) {
    const control = builder.elements.namedItem(name);
    const input = control instanceof HTMLInputElement ? control : undefined;
    if (input?.list) {
      for (const id of splitIds(input.value)) query.append(name, id);
    } else if (input?.type === "number") {
      // The field takes 1e1 for a 10, but the API does not.
      if (input.value) query.append(name, String(input.valueAsNumber));
    } else if (String(value).trim()) {
      query.append(name, String(value).trim());
    }
  }
  const path = builder.dataset["builder"] ?? "";
  return query.size ? `${path}?${query}` : path;
}

/** Set the filters of the page to those of a request. */
function write(builder: HTMLFormElement, target: string) {
  const [path, search] = target.split("?");
  const query = new URLSearchParams(path === builder.dataset["builder"] ? search : "limit=1");
  for (const control of builder.elements) {
    if (control instanceof HTMLInputElement && control.type === "checkbox") {
      control.checked = query.getAll(control.name).includes(control.value);
    } else if (control instanceof HTMLInputElement || control instanceof HTMLSelectElement) {
      const values = query.getAll(control.name);
      control.value = control instanceof HTMLInputElement && control.list ? values.join(", ") : (values[0] ?? "");
    }
    if (control instanceof HTMLInputElement) mark(control);
  }
}

class RequestPanel extends HTMLElement {
  #target = "";
  /** List that the filters of the page ask for. The home page has no filters. */
  #path: string | undefined;
  #examples: Record<string, unknown> = {};
  #invalid = false;
  #running: AbortController | undefined;
  #duckedAt = 0;
  #rise: ReturnType<typeof setTimeout> | undefined;
  #change: ReturnType<typeof setTimeout> | undefined;
  #wears: string | null = null;
  /** Whether the visitor prefers the JSON of the examples to their card. */
  #prefersJson = false;
  /** Whether the response on show came from the API and is not an example. */
  #live = false;

  connectedCallback() {
    this.#target = this.dataset["target"] ?? "";
    this.#examples = JSON.parse(this.#find("[data-examples]").textContent);
    this.#wears = outfit(this.#target, this.#examples[this.#target]);
    const builder = document.querySelector<HTMLFormElement>("[data-builder]");
    this.#path = builder?.dataset["builder"];
    const pockets = document.querySelectorAll<HTMLInputElement>("input[name=pocket]");
    const targets = [...pockets].map((pocket) => pocket.value);
    const undo = document.querySelector<HTMLElement>("[data-preset-undo]");
    let restore: (() => void) | undefined;
    const clearUndo = () => {
      restore = undefined;
      if (undo) undo.hidden = true;
    };
    const build = (form: HTMLFormElement) => {
      const inputs = form.querySelectorAll<HTMLInputElement>("input[list], input[type=number]");
      const invalid = [...inputs].some((input) => problemOf(input) !== "");
      const target = invalid ? this.#target : read(form);
      for (const pocket of pockets) pocket.checked = !invalid && pocket.value === target;
      this.#pick(target, invalid);
    };
    for (const pocket of pockets) {
      pocket.addEventListener("change", () => {
        if (builder && undo) {
          const previousPreset = !this.#invalid && targets.includes(this.#target) ? this.#target : undefined;
          const controls = previousPreset
            ? []
            : builder.querySelectorAll<HTMLInputElement | HTMLSelectElement>("input, select");
          const previous = Array.from(controls, (control) => ({
            control,
            value: control.value,
            checked: control instanceof HTMLInputElement && control.checked,
          }));
          restore = () => {
            if (previousPreset) {
              open(previousPreset);
            } else {
              for (const { control, value, checked } of previous) {
                control.value = value;
                if (control instanceof HTMLInputElement) {
                  control.checked = checked;
                  mark(control);
                }
              }
              build(builder);
            }
            (document.querySelector<HTMLInputElement>("input[name=pocket]:checked") ?? pocket).focus();
          };
          write(builder, pocket.value);
          undo.hidden = false;
        }
        this.#pick(pocket.value);
      });
    }
    undo?.querySelector("[data-undo]")?.addEventListener("click", () => {
      restore?.();
      clearUndo();
    });
    builder?.addEventListener("input", ({ target }) => {
      clearUndo();
      // An id is not wrong while it is being written, only when the field is left.
      if (target instanceof HTMLInputElement && target.ariaInvalid) mark(target);
      build(builder);
    });
    // Not on change: a number field does not send it for text that is not a number.
    builder?.addEventListener("focusout", ({ target }) => {
      if (target instanceof HTMLInputElement) mark(target);
    });
    // Leaving a field can show its error, which would move the button away before the click.
    builder?.querySelector("[type=reset]")?.addEventListener("mousedown", (event) => event.preventDefault());
    builder?.addEventListener("reset", (event) => {
      event.preventDefault();
      clearUndo();
      write(builder, "");
      build(builder);
    });
    for (const button of this.querySelectorAll<HTMLElement>("[data-copy]")) {
      button.addEventListener("click", () => {
        if (!this.#invalid) copy(button, this.#find("[data-curl]"));
      });
    }
    this.#find("form").addEventListener("submit", (event) => {
      event.preventDefault();
      if (this.#submit.ariaDisabled !== "true") this.#run();
    });
    this.#find("[data-view]").addEventListener("click", () => {
      const asJson = !this.#find("[data-card]").hidden;
      if (!this.#live) this.#prefersJson = asJson;
      this.#view(asJson);
    });
    this.#keepKey();
    this.#followScroll();

    const names = [...(builder?.elements ?? [])].map((control) => control.getAttribute("name") ?? "");
    const saved = () => targetFrom(location.search, this.#path, names.filter(Boolean), targets);
    const open = (target: string) => {
      if (builder) write(builder, target);
      if (builder && !targets.includes(target)) return build(builder);
      for (const pocket of pockets) pocket.checked = pocket.value === target;
      this.#pick(target);
    };
    const first = saved();
    if (first) open(first);
    this.#accountLinks();
    window.addEventListener("popstate", () => {
      const target = saved() ?? this.dataset["target"] ?? "";
      // The links inside the page also get here, and they must not clear the response.
      if (target !== this.#target) {
        clearUndo();
        open(target);
      }
    });
  }

  /** Keep the key while the tab is open, so that another page does not ask for it again. */
  #keepKey() {
    const key = this.#key;
    try {
      key.value = sessionStorage.getItem(KEY) ?? "";
      key.addEventListener("input", () => sessionStorage.setItem(KEY, key.value.trim()));
    } catch (error) {
      console.warn("This browser does not let the page keep the key.", error);
    }
    key.addEventListener("input", () => {
      if (key.ariaInvalid === "true") {
        this.#clearKeyError();
        this.#fail("");
      }
    });
    const reveal = this.#find("[data-reveal]");
    reveal.addEventListener("click", () => {
      const masked = key.type === "password";
      key.type = masked ? "text" : "password";
      reveal.textContent = masked ? "Hide key" : "Show key";
    });
  }

  /** Repeat the request at the bottom of the window while the panel is out of view. */
  #followScroll() {
    const bar = this.#find("[data-bar]");
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry) bar.hidden = entry.isIntersecting || entry.boundingClientRect.top >= 0;
      },
    );
    observer.observe(this);
  }

  #find<Element extends HTMLElement>(selector: string): Element {
    const element = this.querySelector<Element>(selector);
    if (!element) throw new Error(`request-panel has no ${selector}`);
    return element;
  }

  #accountLinks() {
    const search = searchFor(this.#target, this.#path, this.dataset["target"] ?? "");
    const from = `${location.pathname}${search}#request`;
    const query = new URLSearchParams({ from });
    for (const link of document.querySelectorAll<HTMLAnchorElement>("[data-account-link]")) {
      link.href = `/account?${query}`;
    }
  }

  #pick(target: string, invalid = false) {
    this.#running?.abort();
    this.#target = target;
    this.#invalid = invalid;
    this.#updateActions();
    this.#find("[data-curl]").textContent = invalid
      ? "Correct or clear the invalid filters to build this request."
      : curl(this.dataset["origin"] ?? "", target);
    this.#find("[data-short]").textContent = invalid ? "Check the filters" : `GET ${target}`;
    if (invalid) {
      this.#show("Correct or clear the invalid filters to preview or run this request.", undefined);
      return;
    }
    const search = searchFor(target, this.#path, this.dataset["target"] ?? "");
    history.replaceState(history.state, "", `${location.pathname}${search}${location.hash}`);
    this.#accountLinks();
    const example = this.#examples[target];
    this.#show(
      example
        ? summary("Example response", example)
        : this.#key.required
          ? "No saved example for these filters. Enter your API key and run the live request."
          : "No saved example for these filters. Run the live request to see the response.",
      example,
      false,
    );
  }

  #show(status: string, body: unknown, live = true) {
    this.#live = live;
    this.#find("[data-status]").textContent = status;
    const json = this.#find("[data-json]");
    json.textContent = JSON.stringify(body, null, 2) ?? "";
    json.scrollTop = 0;
    const card = itemCard(this.#target, body);
    if (card) {
      this.#find("[data-card-name]").textContent = card.name;
      this.#find("[data-card-kind]").textContent = card.kind;
      this.#find("[data-card-description]").textContent = card.description;
      this.#find<HTMLAnchorElement>("[data-card-wiki]").href = card.wikiUrl;
      const facts = card.facts.map((fact) => {
        const item = document.createElement("li");
        item.textContent = fact;
        return item;
      });
      this.#find("[data-card-facts]").replaceChildren(...facts);
      this.#find("[data-card]").scrollTop = 0;
    }
    this.#find("[data-view]").hidden = !card;
    this.#view(!card || live || this.#prefersJson);
    json.hidden ||= body === undefined;
    const { data } = (body ?? {}) as { data?: unknown[] };
    const wears = outfit(this.#target, body);
    this.#dress(wears, data?.length === 0 ? NOTHING : (wornLines[wears ?? ""] ?? ""));
    this.#fail("");
    this.#clearKeyError();
  }

  #view(asJson: boolean) {
    this.#find("[data-json]").hidden = !asJson;
    this.#find("[data-card]").hidden = asJson;
    this.#find("[data-view]").textContent = asJson ? "Show card" : "Show JSON";
  }

  /** Change what the cat has on. It ducks for it, unless a request already keeps it down. */
  #dress(wears: string | null, line: string) {
    // The arrow keys can pick another pocket before the cat has changed.
    const changing = this.#change !== undefined;
    clearTimeout(this.#change);
    const change = () => {
      this.#change = undefined;
      for (const worn of this.querySelectorAll<SVGElement>("[data-worn]")) {
        worn.toggleAttribute("data-off", worn.dataset["worn"] !== wears);
      }
      this.#say(line);
    };
    const same = wears === this.#wears;
    this.#wears = wears;
    if ((same && !changing) || this.#running) {
      change();
      return;
    }
    clearTimeout(this.#rise);
    this.#duck(true);
    this.#change = setTimeout(() => {
      change();
      if (!this.#running) this.#duck(false);
    }, HIDE);
  }

  #say(line: string) {
    const speech = this.#find("[data-speech]");
    speech.textContent = line;
    speech.hidden = !line;
  }

  #duck(down: boolean) {
    const cat = this.#find("[data-cat]");
    cat.classList.toggle(cat.dataset["ducked"] ?? "", down);
  }

  #clearKeyError() {
    this.#key.removeAttribute("aria-invalid");
    this.#key.setAttribute("aria-describedby", "api-key-hint");
  }

  #keyError(message: string) {
    this.#key.ariaInvalid = "true";
    this.#key.setAttribute("aria-describedby", "request-problem api-key-hint");
    this.#fail(message, true);
  }

  #updateActions() {
    this.#submit.ariaDisabled = this.#invalid || this.#running ? "true" : null;
    for (const button of this.querySelectorAll<HTMLButtonElement>("[data-copy]")) {
      button.ariaDisabled = this.#invalid ? "true" : null;
    }
  }

  #fail(message: string, needsKey = false) {
    const notice = this.#find("[data-notice]");
    notice.hidden = !message;
    this.#find("[data-message]").textContent = message;
    this.#find("[data-get-key]").hidden = !needsKey;
  }

  get #key(): HTMLInputElement {
    return this.#find("input");
  }

  get #submit(): HTMLButtonElement {
    return this.#find("[type=submit]");
  }

  async #run() {
    const key = this.#key.value.trim();
    const running = new AbortController();
    const responsePromise = liveRequest(this.#target, key, this.#key.required, running.signal);
    if (!responsePromise) {
      this.#keyError("Enter your API key to run a live request.");
      this.#key.focus();
      return;
    }
    this.#running = running;
    this.#busy(true);
    this.#find("[data-status]").textContent = "Running";
    this.#fail("");
    try {
      const response = await responsePromise;
      const body = (await readJson(response)) as ErrorBody | undefined;
      if (running.signal.aborted) return;
      const left = response.headers.get("X-RateLimit-Remaining");
      this.#show(summary(`Response ${response.status}`, body, left), body);
      if (response.status === 401) {
        this.#say(STRANGER);
        this.#keyError(
          key
            ? "The API did not accept this key. Check that you copied all of it."
            : "This API needs a key. Write yours above.",
        );
      } else if (response.status === 429) {
        this.#say(TIRED);
        const period = response.headers.get("X-RateLimit-Daily-Remaining") === "0" ? "today" : "this minute";
        const wait = waitText(response.headers.get("Retry-After"));
        this.#fail(`This key has used its requests for ${period}. Try again in ${wait}.`);
      } else if (!body) {
        this.#fail("The answer did not come from the API: it is not JSON. Try again in a minute.");
      } else if (body.error) {
        const [detail] = body.error.details;
        this.#fail(detail ? `${detail.field}: ${detail.message}.` : `${body.error.message}.`);
      }
    } catch (error) {
      if (running.signal.aborted) return;
      console.error(error);
      this.#show("No response", undefined);
      this.#say(SILENCE);
      this.#fail("The API did not answer. Check your connection and run it again.");
    } finally {
      this.#running = undefined;
      this.#busy(false);
    }
  }

  #busy(busy: boolean) {
    const button = this.#submit;
    button.style.minWidth = busy ? `${button.offsetWidth}px` : "";
    // A disabled button would lose the focus.
    this.#updateActions();
    button.textContent = busy ? "Running" : "Run live request";
    clearTimeout(this.#rise);
    if (busy) {
      this.#duckedAt = performance.now();
      this.#duck(true);
    } else {
      const left = DUCK - (performance.now() - this.#duckedAt);
      this.#rise = setTimeout(() => this.#duck(false), Math.max(0, left));
    }
  }
}

customElements.define("request-panel", RequestPanel);
