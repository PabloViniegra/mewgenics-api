import { copy } from "./copy";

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

const NO_ANSWER = "The API did not answer. Check your connection and try again.";

/** What to tell the visitor about an answer that is not the expected one. */
function problem(response: Response): string {
  const seconds = Number(response.headers.get("Retry-After"));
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
      return `Too many changes. Try again in ${Math.max(1, Math.ceil(seconds / 60))} min.`;
    case 503:
      return "Accounts are not available right now. Your keys are safe; try again in a minute.";
    default:
      return `The API could not do it (error ${response.status}). Try again later.`;
  }
}

class AccountDesk extends HTMLElement {
  /** Id of the key that can still be copied. */
  #created = "";

  connectedCallback() {
    this.#find("[data-retry]").addEventListener("click", () => this.#load());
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
      this.#create();
    });
    this.#start();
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
    this.#tell("The sign-in did not finish. Try again.");
    address.searchParams.delete("error");
    history.replaceState(null, "", address);
  }

  #show(view: View) {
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

  #tell(message: string) {
    this.#find("[data-notice]").hidden = !message;
    this.#find("[data-notice] p").textContent = message;
  }

  async #load() {
    this.#tell("");
    let response: Response;
    try {
      response = await fetch("/auth/account");
    } catch (error) {
      console.error(error);
      this.#tell(NO_ANSWER);
      this.#show("failed");
      return;
    }
    if (response.ok) {
      this.#fill(await response.json());
      this.#show("signed-in");
    } else if (response.status === 401) {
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
    const button = this.#find<HTMLButtonElement>("[data-create] button");
    button.disabled = true;
    button.textContent = "Creating";
    const response = await this.#send("POST", "/auth/keys", { name: name.value });
    button.disabled = false;
    button.textContent = "Create key";
    if (!response) return;
    const { key, ...stored } = (await response.json()) as Key & { key: string };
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
  async #send(method: string, path: string, body?: object): Promise<Response | undefined> {
    this.#tell("");
    try {
      const response = await fetch(path, {
        method,
        ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
      });
      // Another tab may have revoked the key already.
      if (response.ok || (method === "DELETE" && response.status === 404)) return response;
      if (response.status === 401) this.#leave();
      this.#tell(problem(response));
    } catch (error) {
      console.error(error);
      this.#tell(NO_ANSWER);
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
