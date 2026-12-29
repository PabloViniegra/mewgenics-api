/** A heading for a response, with the matches when it is a list and the requests left if known. */
export function summary(title: string, body: unknown, left: string | null = null): string {
  const parts = [title];
  const { pagination } = (body ?? {}) as { pagination?: { total: number } };
  if (pagination) {
    const { total } = pagination;
    parts.push(`${total.toLocaleString("en")} ${total === 1 ? "match" : "matches"}`);
  }
  if (left !== null) parts.push(`${left} requests left this minute`);
  return parts.join(", ");
}

/** The JSON of a response, or nothing when it is something else, such as the error page of a proxy. */
export async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    console.error(error);
    return undefined;
  }
}
