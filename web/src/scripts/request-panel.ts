import { copy } from "./copy";
import { curl } from "./request";

interface ErrorBody {
  error?: { message: string; details: { field: string; message: string }[] };
}

/** The request that the filters of the page describe. */
function read(builder: HTMLFormElement): string {
  const query = new URLSearchParams();
  for (const [name, value] of new FormData(builder)) {
    const control = builder.elements.namedItem(name);
    const several = control instanceof HTMLInputElement && control.list;
    for (const part of several ? String(value).split(",") : [String(value)]) {
      if (part.trim()) query.append(name, part.trim());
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
      control.value = query.get(control.name) ?? "";
    }
  }
}

class RequestPanel extends HTMLElement {
  #target = "";
  #examples: Record<string, unknown> = {};
  #running: AbortController | undefined;

  connectedCallback() {
    this.#target = this.dataset["target"] ?? "";
    this.#examples = JSON.parse(this.#find("[data-examples]").textContent);
    const builder = document.querySelector<HTMLFormElement>("[data-builder]");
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
    builder?.addEventListener("input", () => build(builder));
    builder?.addEventListener("reset", (event) => {
      event.preventDefault();
      write(builder, "");
      build(builder);
    });
    const copyButton = this.#find("[data-copy]");
    copyButton.addEventListener("click", () => copy(copyButton, this.#find("[data-curl]")));
    this.#find("form").addEventListener("submit", (event) => {
      event.preventDefault();
      this.#run();
    });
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
    const example = this.#examples[target];
    this.#show(example ? "Example response" : "Run it to see the response", example);
  }

  #show(status: string, body: unknown) {
    this.#find("[data-status]").textContent = status;
    const json = this.#find("[data-json]");
    json.textContent = JSON.stringify(body, null, 2) ?? "";
    json.hidden = body === undefined;
    json.scrollTop = 0;
    this.#fail("");
    this.#key.removeAttribute("aria-invalid");
  }

  #fail(message: string) {
    const notice = this.#find("[data-notice]");
    notice.hidden = !message;
    this.#find("[data-notice] p").textContent = message;
  }

  get #key(): HTMLInputElement {
    return this.#find("input");
  }

  async #run() {
    const running = new AbortController();
    this.#running = running;
    this.#busy(true);
    this.#fail("");
    try {
      const key = this.#key.value.trim();
      const response = await fetch(this.#target, {
        headers: key ? { "X-API-Key": key } : {},
        signal: running.signal,
      });
      const body: ErrorBody = await response.json();
      this.#show(this.#summary(response), body);
      if (response.status === 401) {
        this.#key.setAttribute("aria-invalid", "true");
        this.#fail(
          key
            ? "The API did not accept this key. Check that you copied all of it, or create another."
            : "This API needs a key. Write yours, or create one in Your keys.",
        );
      } else if (response.status === 429) {
        const minutes = Math.ceil(Number(response.headers.get("Retry-After")) / 60);
        this.#fail(`This key has used its requests. Try again in ${minutes} min.`);
      } else if (body.error) {
        const [detail] = body.error.details;
        this.#fail(detail ? `${detail.field}: ${detail.message}.` : `${body.error.message}.`);
      }
    } catch (error) {
      if (running.signal.aborted) return;
      console.error(error);
      this.#fail("The API did not answer. Check your connection and run it again.");
    } finally {
      this.#busy(false);
    }
  }

  #summary(response: Response): string {
    const left = response.headers.get("X-RateLimit-Remaining");
    const status = `Response ${response.status}`;
    return left === null ? status : `${status}, ${left} requests left this minute`;
  }

  #busy(busy: boolean) {
    const button = this.#find<HTMLButtonElement>("[type=submit]");
    button.disabled = busy;
    button.textContent = busy ? "Running" : "Run with your key";
    const cat = this.#find("[data-cat]");
    cat.classList.toggle(cat.dataset["ducked"] ?? "", busy);
  }
}

customElements.define("request-panel", RequestPanel);
