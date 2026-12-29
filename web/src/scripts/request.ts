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
