import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

test("the documentation menu opens the MCP guide with a keyless local configuration", (t) => {
  const cache = fileURLToPath(new URL("../.astro/", import.meta.url));
  mkdirSync(cache, { recursive: true });
  const output = mkdtempSync(join(cache, "mcp-guide-test-"));
  t.after(() => rmSync(output, { recursive: true, force: true }));
  execFileSync(process.execPath, ["node_modules/astro/bin/astro.mjs", "build", "--outDir", output], {
    cwd: new URL("../", import.meta.url),
    env: { ...process.env, PUBLIC_API_KEY_REQUIRED: "false" },
  });

  const home = readFileSync(join(output, "index.html"), "utf8");
  const contents = home.match(/<nav\b[^>]*aria-label="Contents"[^>]*>[\s\S]*?<\/nav>/)?.[0];
  assert.ok(contents, "the home page has a documentation menu");
  assert.match(contents, /<a\b[^>]*href="\/mcp-guide"/);

  const guide = readFileSync(join(output, "mcp-guide", "index.html"), "utf8");
  assert.match(guide, /<h1>MCP for AI agents<\/h1>/);
  assert.match(guide, /\[mcp_servers\.mewgenics\]\s+url = &quot;http:\/\/localhost:8000\/mcp&quot;/);
  assert.ok(!/env_http_headers|MEWGENICS_API_KEY/.test(guide), "local Codex configuration needs no API key");
});
