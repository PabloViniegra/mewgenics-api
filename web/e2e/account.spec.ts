import { expect, test } from "./site";

const stored = {
  id: "k1",
  name: "discord-bot",
  hint: "abcd",
  created_at: "2026-12-28T10:00:00+00:00",
};

test("a new key is shown once", async ({ page }) => {
  const key = { ...stored, id: "k2", name: "website", hint: "wxyz" };
  let sent: unknown;
  await page.route("**/auth/account", (route) =>
    route.fulfill({ json: { name: "Visitor", keys: [stored] } }),
  );
  await page.route("**/auth/keys", (route) => {
    sent = route.request().postDataJSON();
    return route.fulfill({ status: 201, json: { ...key, key: "whole-key-wxyz" } });
  });
  await page.goto("/account");
  await page.getByLabel("Name of the new key").fill("website");
  await page.getByRole("button", { name: "Create key" }).click();
  await expect(page.getByText("whole-key-wxyz")).toBeVisible();
  await expect(page.getByRole("button", { name: "Revoke website" })).toBeVisible();
  expect(sent).toEqual({ name: "website" });

  await page.route("**/auth/account", (route) =>
    route.fulfill({ json: { name: "Visitor", keys: [stored, key] } }),
  );
  await page.reload();
  await expect(page.getByRole("button", { name: "Revoke website" })).toBeVisible();
  await expect(page.getByText("whole-key-wxyz")).toHaveCount(0);
});

test("a key is revoked only after confirming it", async ({ page }) => {
  const revoked: string[] = [];
  await page.route("**/auth/account", (route) =>
    route.fulfill({ json: { name: "Visitor", keys: [stored] } }),
  );
  await page.route("**/auth/keys/*", (route) => {
    revoked.push(`${route.request().method()} ${new URL(route.request().url()).pathname}`);
    return route.fulfill({ status: 204 });
  });
  await page.goto("/account");
  const revoke = page.getByRole("button", { name: "Revoke discord-bot" });
  const dialog = page.getByRole("dialog");
  await revoke.click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toBeHidden();
  expect(revoked).toEqual([]);

  await revoke.click();
  await dialog.getByRole("button", { name: "Revoke key" }).click();
  await expect(revoke).toHaveCount(0);
  await expect(page.getByText("You have no keys yet.")).toBeVisible();
  expect(revoked).toEqual(["DELETE /auth/keys/k1"]);
});
