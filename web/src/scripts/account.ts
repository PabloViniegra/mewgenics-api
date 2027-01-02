import { copy } from "./copy.ts";
import { requestReturn } from "./page-address.ts";
import { API_KEY_STORAGE } from "./request.ts";
import { waitText } from "./wait.ts";

interface Key {
  id: string;
  name: string;
  hint: string;
  created_at: string;
}

interface Account {
  name: string;
  keys: Key[];
}

type View = "loading" | "failed" | "no-accounts" | "signed-out" | "signed-in";

const NOTICE = "[data-notice]";
const CREATE_NOTICE = "[data-create-notice]";
const NO_ANSWER = "The API did not answer. Check your connection and try again.";
const REQUEST_RETURN = "request-return";

/** What to tell the visitor about an answer that is not the expected one. */
function problem(response: Response): string {
  switch (response.status) {
    case 401:
      return "Your session has ended. Sign in again.";
    case 403:
      return "The API only accepts changes from its own website. Check the address of this page.";
    case 409:
      return "You already have 3 keys. Revoke one to create another.";
    case 422:
      return "The key needs a name of 1 to 50 characters, not only spaces.";
    case 429:
      return `Too many changes. Try again in ${waitText(response.headers.get("Retry-After"))}.`;
    case 503:
      return "Accounts are not available right now. Your keys are safe; try again in a minute.";
    default:
      return `The API could not do it (error ${response.status}). Try again later.`;
  }
}

class AccountDesk extends HTMLElement {
  /** Id of the key that can still be copied. */
  #created = "";
  #view: View = "loading";

  connectedCallback() {
    this.#returnLink();
    this.#find("[data-retry]").addEventListener("click", async () => {
      await this.#load();
      this.querySelector<HTMLElement>("[data-view]:not([hidden]) [data-landing]")?.focus();
    });
    this.#find("[data-log-out]").addEventListener("click", async () => {
      if (await this.#send("POST", "/auth/logout")) this.#leave("You have logged out. ");
    });
    this.#find("[data-delete]").addEventListener("click", async () => {
      if (!(await this.#confirm("Delete your account and all its keys?", "Delete account"))) return;
      if (await this.#send("DELETE", "/auth/account")) this.#leave("Your account is deleted. ");
    });
    const copyButton = this.#find("[data-copy]");
    copyButton.addEventListener("click", () => copy(copyButton, this.#find("[data-key]")));
    this.#find("[data-create]").addEventListener("submit", (event) => {
      event.preventDefault();
      if (this.#createButton.ariaDisabled !== "true") this.#create();
    });
    this.#find("#key-name").addEventListener("input", ({ currentTarget }) => {
      (currentTarget as HTMLInputElement).ariaInvalid = null;
      this.#tell("", CREATE_NOTICE);
    });
    this.#start();
  }

  #returnLink() {
    const address = new URL(location.href);
    const paths: string[] = JSON.parse(this.dataset["requestPaths"] ?? "[]");
    const from = (value: string | null) => requestReturn(value, address.origin, paths);
    let target = from(address.searchParams.get("from"));
    try {
      target ??= from(sessionStorage.getItem(REQUEST_RETURN));
      sessionStorage.removeItem(REQUEST_RETURN);
      if (target) {
        const request = target;
        address.searchParams.set("from", request);
        history.replaceState(history.state, "", address);
        for (const link of this.querySelectorAll("[data-sign-in-link]")) {
          link.addEventListener("click", () => sessionStorage.setItem(REQUEST_RETURN, request));
        }
      }
    } catch (error) {
      console.warn("This browser does not let the page keep the return link.", error);
    }
    if (target) this.#find<HTMLAnchorElement>("[data-return-request]").href = target;
  }

  #find<Element extends HTMLElement>(selector: string): Element {
    const element = this.querySelector<Element>(selector);
    if (!element) throw new Error(`account-desk has no ${selector}`);
    return element;
  }

  async #start() {
    await this.#load();
    const address = new URL(location.href);
    if (address.searchParams.get("error") !== "sign_in_failed") return;
    this.#tell("The sign-in did not finish. Try again in a moment.");
    address.searchParams.delete("error");
    history.replaceState(null, "", address);
  }

  #show(view: View) {
    this.#view = view;
    if (view === "signed-out") {
      try {
        sessionStorage.removeItem(API_KEY_STORAGE);
      } catch (error) {
        console.warn("This browser does not let the page clear the API key.", error);
      }
    }
    for (const element of this.querySelectorAll<HTMLElement>("[data-view]")) {
      element.hidden = element.dataset["view"] !== view;
    }
    if (view !== "signed-in") this.#forget();
  }

  #forget() {
    this.#created = "";
    this.#find("[data-created]").hidden = true;
    this.#find("[data-key]").textContent = "";
  }

  #leave(goodbye = "") {
    this.#show("signed-out");
    this.#find("[data-goodbye]").textContent = goodbye;
    this.#find("[data-sign-in]").focus();
  }

  #tell(message: string, notice = NOTICE) {
    this.#find(notice).hidden = !message;
    this.#find(`${notice} p`).textContent = message;
  }

  get #createButton(): HTMLButtonElement {
    return this.#find("[data-create] button");
  }

  async #load() {
    this.#tell("");
    this.#show("loading");
    let response: Response;
    try {
      response = await fetch("/auth/account");
      if (response.ok) {
        this.#fill(await response.json());
        this.#show("signed-in");
        return;
      }
    } catch (error) {
      console.error(error);
      this.#tell(NO_ANSWER);
      this.#show("failed");
      return;
    }
    if (response.status === 401) {
      this.#show("signed-out");
    } else if (response.status === 404) {
      this.#show("no-accounts");
    } else {
      this.#tell(problem(response));
      this.#show("failed");
    }
  }

  #fill({ name, keys }: Account) {
    this.#find("[data-name]").textContent = name;
    this.#find("[data-keys]").replaceChildren(...keys.map((key) => this.#row(key)));
    this.#count();
  }

  #count() {
    this.#find("[data-empty]").hidden = this.#find("[data-keys]").childElementCount > 0;
  }

  #row({ id, name, hint, created_at }: Key): Node {
    const row = document.importNode(
      this.#find<HTMLTemplateElement & HTMLElement>("[data-key-row]").content,
      true,
    );
    const created = new Date(created_at).toLocaleDateString("en", { dateStyle: "medium" });
    const find = (selector: string) => row.querySelector(selector) as HTMLElement;
    find("[data-key-name]").textContent = name;
    find("[data-key-detail]").textContent = `Ends in ${hint}, created on ${created}`;
    const button = find("button");
    button.setAttribute("aria-label", `Revoke ${name}`);
    button.addEventListener("click", async () => {
      const question = `Revoke ${name}? Whatever uses this key will stop working.`;
      if (!(await this.#confirm(question, "Revoke key"))) return;
      if (!(await this.#send("DELETE", `/auth/keys/${encodeURIComponent(id)}`))) return;
      button.closest("li")?.remove();
      this.#count();
      if (id === this.#created) this.#forget();
      this.#find("[data-keys-title]").focus();
    });
    return row;
  }

  async #create() {
    const name = this.#find<HTMLInputElement>("#key-name");
    const button = this.#createButton;
    // A disabled button would lose the focus.
    button.ariaDisabled = "true";
    button.textContent = "Creating";
    const response = await this.#send("POST", "/auth/keys", { name: name.value }, CREATE_NOTICE);
    button.ariaDisabled = null;
    button.textContent = "Create key";
    if (!response) {
      // The length is limited by the field, so the API only refuses a name without letters.
      name.ariaInvalid = name.value.trim() ? null : "true";
      if (name.checkVisibility()) name.focus();
      return;
    }
    const { key, ...stored } = (await response.json()) as Key & { key: string };
    // The visitor may have logged out before the answer, and the key must not stay in the page.
    if (this.#view !== "signed-in") return;
    this.#created = stored.id;
    this.#find("[data-key]").textContent = key;
    this.#find("[data-keys]").append(this.#row(stored));
    this.#count();
    const created = this.#find("[data-created]");
    created.hidden = false;
    name.value = "";
    created.focus();
  }

  /** Ask the API for a change. Returns nothing, and says why, when it was not made. */
  async #send(
    method: string,
    path: string,
    body?: object,
    notice = NOTICE,
  ): Promise<Response | undefined> {
    this.#tell("");
    this.#tell("", CREATE_NOTICE);
    try {
      const response = await fetch(path, {
        method,
        ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
      });
      // Another tab may have revoked the key already.
      if (response.ok || (method === "DELETE" && path.startsWith("/auth/keys/") && response.status === 404)) {
        return response;
      }
      const ended = response.status === 401;
      if (ended) this.#leave();
      this.#tell(problem(response), ended ? NOTICE : notice);
    } catch (error) {
      console.error(error);
      this.#tell(NO_ANSWER, notice);
    }
    return undefined;
  }

  #confirm(question: string, action: string): Promise<boolean> {
    const dialog = this.#find<HTMLDialogElement>("dialog");
    this.#find("[data-question]").textContent = question;
    this.#find("[data-yes]").textContent = action;
    dialog.returnValue = "";
    dialog.showModal();
    return new Promise((resolve) => {
      dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), { once: true });
    });
  }
}

customElements.define("account-desk", AccountDesk);
