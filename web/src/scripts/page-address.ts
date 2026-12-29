/** Name of the pocket of a request to another path, such as `mage` for `/v1/classes/mage`. */
export function pocketName(target: string): string {
  return target.split("?")[0]?.split("/").at(-1) ?? "";
}

/**
 * The query that a page needs in its address to open with a request. `path` is the list that its
 * filters ask for, and `initial` the request that the page opens with when it has no query.
 */
export function searchFor(target: string, path: string | undefined, initial: string): string {
  if (target === initial) return "";
  const [own, query] = target.split("?");
  if (own !== path) return `?pocket=${pocketName(target)}`;
  return query ? `?${query}` : "?filters=none";
}

/** The request in the address of a page, or nothing if the address does not have one. */
export function targetFrom(
  search: string,
  path: string | undefined,
  filters: string[],
  pockets: string[],
): string | undefined {
  const query = new URLSearchParams(search);
  const pocket = query.get("pocket");
  if (pocket !== null) return pockets.find((target) => pocketName(target) === pocket);
  if (path === undefined) return undefined;
  if (query.get("filters") === "none") return path;
  // Links from other sites can add parameters of their own.
  const own = [...query].filter(([name]) => filters.includes(name));
  return own.length ? `${path}?${new URLSearchParams(own)}` : undefined;
}

/** Only reference pages can receive a visitor returning from key creation. */
export function requestReturn(value: string | null, origin: string, paths: string[]): string | undefined {
  if (!value?.startsWith("/") || !URL.canParse(value, origin)) return undefined;
  const url = new URL(value, origin);
  if (url.origin !== origin || !paths.includes(url.pathname.replace(/\/$/, "") || "/")) return undefined;
  return `${url.pathname}${url.search}#request`;
}
