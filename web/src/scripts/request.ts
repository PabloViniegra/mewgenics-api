export const API_KEY_STORAGE = "api-key";

function option(name: string, value: string): string {
  if (/^[\w.-]+$/.test(value)) return `-d ${name}=${value}`;
  return `--data-urlencode '${name}=${value.replaceAll("'", `'\\''`)}'`;
}

/** The curl command for a path of the API with its parameters, such as `/v1/items?slot=neck`. */
export function curl(origin: string, target: string): string {
  const [path, query] = target.split("?");
  const options = [...new URLSearchParams(query)].map(([name, value]) => option(name, value));
  return [
    `curl ${options.length ? "-G " : ""}${origin}${path}`,
    ...(options.length ? [`  ${options.join(" ")}`] : []),
    `  -H "X-API-Key: $KEY"`,
  ].join(" \\\n");
}

export function liveRequest(
  target: string,
  key: string,
  keyRequired: boolean,
  signal: AbortSignal,
): Promise<Response> | undefined {
  if (keyRequired && !key) return undefined;
  return fetch(target, { headers: key ? { "X-API-Key": key } : {}, signal });
}

/** Keep the key while the tab is open, so that another page does not ask for it again. */
export function keepKey(
  key: EventTarget & Pick<HTMLInputElement, "type" | "value">,
  reveal: EventTarget & Pick<HTMLElement, "textContent">,
) {
  const mask = (masked: boolean) => {
    key.type = masked ? "password" : "text";
    reveal.textContent = masked ? "Show key" : "Hide key";
  };
  const restore = () => {
    mask(true);
    try {
      key.value = sessionStorage.getItem(API_KEY_STORAGE) ?? "";
    } catch (error) {
      key.value = "";
      console.warn("This browser does not let the page restore the key.", error);
    }
  };
  restore();
  // The back button can restore the old field after logout.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) restore();
  });
  key.addEventListener("input", () => {
    try {
      sessionStorage.setItem(API_KEY_STORAGE, key.value.trim());
    } catch (error) {
      console.warn("This browser does not let the page keep the key.", error);
    }
  });
  reveal.addEventListener("click", () => mask(key.type !== "password"));
}
