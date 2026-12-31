import { readFileSync } from "node:fs";
import { test as base, expect } from "@playwright/test";

interface Hosting {
  hosting: { headers: { source: string; headers: { key: string; value: string }[] }[] };
}

const { hosting }: Hosting = JSON.parse(
  readFileSync(new URL("../../firebase.json", import.meta.url), "utf8"),
);
const policy = hosting.headers
  .flatMap(({ headers }) => headers)
  .find(({ key }) => key === "Content-Security-Policy-Report-Only")?.value;
if (!policy) throw new Error("firebase.json has no Content-Security-Policy-Report-Only");

/** Pages served as in Hosting, with the policy on trial already enforced. */
export const test = base.extend({
  page: async ({ page }, use) => {
    const refused: string[] = [];
    page.on("console", (message) => {
      if (message.text().includes("Content Security Policy")) refused.push(message.text());
    });
    await page.route("**/*", async (route) => {
      if (route.request().resourceType() !== "document") return route.fallback();
      const response = await route.fetch();
      await route.fulfill({
        response,
        headers: { ...response.headers(), "content-security-policy": policy },
      });
    });
    await use(page);
    expect(refused).toEqual([]);
  },
});

export { expect };
