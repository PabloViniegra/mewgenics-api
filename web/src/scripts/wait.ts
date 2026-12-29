/** How long to wait, from the seconds of a `Retry-After` header. */
export function waitText(retryAfter: string | null): string {
  const minutes = Math.max(1, Math.ceil(Number(retryAfter) / 60));
  return minutes < 60 ? `${minutes} min` : `${Math.ceil(minutes / 60)} h`;
}
