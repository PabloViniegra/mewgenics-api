import { copy } from "./copy";
import { idsProblem, numberProblem, splitIds } from "./filter-values";
import { searchFor, targetFrom } from "./page-address";
import { curl } from "./request";
import { readJson, summary } from "./response";
import { waitText } from "./wait";

const KEY = "api-key";
/** Milliseconds that the cat stays down at least. With a fast answer the gesture would not be seen. */
const DUCK = 400;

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

/** The request that the filters of the page describe, without the values that are not valid. */
function read(builder: HTMLFormElement): string {
  const query = new URLSearchParams();
  for (const [name, value] of new FormData(builder)) {
    const control = builder.elements.namedItem(name);
    const input = control instanceof HTMLInputElement ? control : undefined;
    if (input?.list) {
      const ids = suggested(input.list);
      for (const id of splitIds(input.value)) if (ids.has(id)) query.append(name, id);
    } else if (input?.type === "number") {
      // The field takes 1e1 for a 10, but the API does not.
      if (input.value && input.validity.valid) query.append(name, String(input.valueAsNumber));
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
  #running: AbortController | undefined;
  #duckedAt = 0;
  #rise: ReturnType<typeof setTimeout> | undefined;

  connectedCallback() {
    this.#target = this.dataset["target"] ?? "";
    this.#examples = JSON.parse(this.#find("[data-examples]").textContent);
    const builder = document.querySelector<HTMLFormElement>("[data-builder]");
    this.#path = builder?.dataset["builder"];
    const pockets = document.querySelectorAll<HTMLInputElement>("input[name=pocket]");
    for (const pocket of pockets) {
      pocket.addEventListener("change", () => {
        if (builder) write(builder, pocket.value);
        this.#pick(pocket.value);
      });
    }
    const build = (form: HTMLFormElement) => {
      const target = read(form);
      for (const pocket of pockets) pocket.checked = pocket.value === target;
      this.#pick(target);
    };
    builder?.addEventListener("input", ({ target }) => {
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
      write(builder, "");
      build(builder);
    });
    for (const button of this.querySelectorAll<HTMLElement>("[data-copy]")) {
      button.addEventListener("click", () => copy(button, this.#find("[data-curl]")));
    }
    this.#find("form").addEventListener("submit", (event) => {
      event.preventDefault();
      if (this.#submit.ariaDisabled !== "true") this.#run();
    });
    this.#keepKey();
    this.#followScroll();

    const names = [...(builder?.elements ?? [])].map((control) => control.getAttribute("name") ?? "");
    const targets = [...pockets].map((pocket) => pocket.value);
    const saved = () => targetFrom(location.search, this.#path, names.filter(Boolean), targets);
    const open = (target: string) => {
      if (builder) write(builder, target);
      if (builder && !targets.includes(target)) return build(builder);
      for (const pocket of pockets) pocket.checked = pocket.value === target;
      this.#pick(target);
    };
    const first = saved();
    if (first) open(first);
    window.addEventListener("popstate", () => {
      const target = saved() ?? this.dataset["target"] ?? "";
      // The links inside the page also get here, and they must not clear the response.
      if (target !== this.#target) open(target);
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
        if (entry) bar.hidden = entry.isIntersecting;
      },
      // The top of the panel is the cat, and the bar covers what is under it.
      { rootMargin: "0px 0px -240px" },
    );
    observer.observe(this);
  }

  #find<Element extends HTMLElement>(selector: string): Element {
    const element = this.querySelector<Element>(selector);
    if (!element) throw new Error(`request-panel has no ${selector}`);
    return element;
  }

  #pick(target: string) {
    this.#running?.abort();
    this.#target = target;
    this.#find("[data-curl]").textContent = curl(this.dataset["origin"] ?? "", target);
    this.#find("[data-short]").textContent = `GET ${target}`;
    const search = searchFor(target, this.#path, this.dataset["target"] ?? "");
    history.replaceState(history.state, "", `${location.pathname}${search}${location.hash}`);
    const example = this.#examples[target];
    this.#show(example ? summary("Example response", example) : "Run it to see the response", example);
  }

  #show(status: string, body: unknown) {
    this.#find("[data-status]").textContent = status;
    const json = this.#find("[data-json]");
    json.textContent = JSON.stringify(body, null, 2) ?? "";
    json.style.visibility = body === undefined ? "hidden" : "";
    json.scrollTop = 0;
    this.#fail("");
    this.#key.removeAttribute("aria-invalid");
    this.#key.setAttribute("aria-describedby", "api-key-hint");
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
    const running = new AbortController();
    this.#running = running;
    this.#busy(true);
    this.#find("[data-status]").textContent = "Running";
    this.#fail("");
    try {
      const key = this.#key.value.trim();
      const response = await fetch(this.#target, {
        headers: key ? { "X-API-Key": key } : {},
        signal: running.signal,
      });
      const body = (await readJson(response)) as ErrorBody | undefined;
      const left = response.headers.get("X-RateLimit-Remaining");
      this.#show(summary(`Response ${response.status}`, body, left), body);
      if (response.status === 401) {
        this.#key.setAttribute("aria-invalid", "true");
        this.#key.setAttribute("aria-describedby", "request-problem api-key-hint");
        this.#fail(
          key
            ? "The API did not accept this key. Check that you copied all of it."
            : "This API needs a key. Write yours above.",
          true,
        );
      } else if (response.status === 429) {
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
      this.#fail("The API did not answer. Check your connection and run it again.");
    } finally {
      this.#busy(false);
    }
  }

  #busy(busy: boolean) {
    const button = this.#submit;
    button.style.minWidth = busy ? `${button.offsetWidth}px` : "";
    // A disabled button would lose the focus.
    button.ariaDisabled = busy ? "true" : null;
    button.textContent = busy ? "Running" : "Run with your key";
    const cat = this.#find("[data-cat]");
    const ducked = cat.dataset["ducked"] ?? "";
    clearTimeout(this.#rise);
    if (busy) {
      this.#duckedAt = performance.now();
      cat.classList.add(ducked);
    } else {
      const left = DUCK - (performance.now() - this.#duckedAt);
      this.#rise = setTimeout(() => cat.classList.remove(ducked), Math.max(0, left));
    }
  }
}

customElements.define("request-panel", RequestPanel);
