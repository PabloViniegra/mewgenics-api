import { origin } from "../data/origin";
import { resourcePages } from "../data/resources";

const paths = ["/", "/keys-and-limits", "/errors", "/changes", "/mcp-guide", "/docker", "/account"];

export function GET() {
  const urls = [...paths, ...resourcePages.map(({ slug }) => `/${slug}`)]
    .map((path) => `  <url><loc>${new URL(path, origin)}</loc></url>`)
    .join("\n");
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>
`);
}
