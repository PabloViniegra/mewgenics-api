import { origin } from "../data/origin";

export function GET() {
  return new Response(`User-agent: *\nAllow: /\n\nSitemap: ${new URL("/sitemap.xml", origin)}\n`);
}
