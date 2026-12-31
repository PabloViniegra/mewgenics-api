import { expect, test } from "./site";

const KEY = "test-key";
const error = (code: string, message: string) => ({ error: { code, message, details: [] } });

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Your API key").fill(KEY);
});

test("a live request sends the key and shows the answer", async ({ page }) => {
  let sent: string | undefined;
  await page.route("**/v1/**", (route) => {
    sent = route.request().headers()["x-api-key"];
    return route.fulfill({
      headers: { "X-RateLimit-Remaining": "59" },
      json: { data: [{ id: "from-the-api" }], pagination: { total: 1, limit: 1, offset: 0 } },
    });
  });
  await page.getByRole("button", { name: "Run live request" }).click();
  await expect(page.locator("[data-status]")).toHaveText(
    "Response 200, 1 match, 59 requests left this minute",
  );
  await expect(page.getByRole("region", { name: "Response body" })).toContainText("from-the-api");
  expect(sent).toBe(KEY);
});

test("a rejected key is marked and offers a new one", async ({ page }) => {
  await page.route("**/v1/**", (route) =>
    route.fulfill({ status: 401, json: error("unauthorized", "Invalid API key") }),
  );
  await page.getByRole("button", { name: "Run live request" }).click();
  const notice = page.locator("#request-problem");
  await expect(notice).toContainText("The API did not accept this key.");
  await expect(notice.getByRole("link", { name: "Get a free key" })).toBeVisible();
  await expect(page.getByLabel("Your API key")).toHaveAttribute("aria-invalid", "true");
});

test("a used up limit says how long to wait", async ({ page }) => {
  await page.route("**/v1/**", (route) =>
    route.fulfill({
      status: 429,
      headers: { "Retry-After": "90", "X-RateLimit-Daily-Remaining": "0" },
      json: error("too_many_requests", "Too many requests"),
    }),
  );
  await page.getByRole("button", { name: "Run live request" }).click();
  await expect(page.locator("#request-problem")).toContainText(
    "This key has used its requests for today. Try again in 2 min.",
  );
});
