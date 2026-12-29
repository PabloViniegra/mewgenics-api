interface Entry {
  name?: unknown;
  slot?: string | null;
}

/** What the cat puts on for a response: the slot of its first item, or the resource of any other record. */
export function outfit(target: string, body: unknown): string | null {
  const resource = /^\/v1\/([a-z-]+)/.exec(target)?.[1];
  const { data } = (body ?? {}) as { data?: Entry[] };
  const entry = data ? data[0] : (body as Entry | undefined);
  // Every record has a name; an error, of the API or of a proxy before it, does not.
  if (!resource || typeof entry?.name !== "string") return null;
  return resource === "items" ? (entry.slot ?? null) : resource;
}
