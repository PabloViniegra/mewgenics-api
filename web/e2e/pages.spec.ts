import { expect, test } from "./site";

test("every page runs its scripts under the content policy", async ({ page, request }) => {
  const sitemap = await (await request.get("/sitemap.xml")).text();
  const paths = [...sitemap.matchAll(/<loc>(.*?)<\/loc>/g)].map(([, url]) => new URL(url ?? "").pathname);
  expect(paths).toContain("/changes");
  await page.route("**/auth/account", (route) => route.fulfill({ status: 401 }));
  await page.setViewportSize({ width: 390, height: 800 });
  for (const path of paths) {
    await page.goto(path);
    const contents = page.getByRole("button", { name: "Contents" });
    await contents.click();
    await expect(contents).toHaveAttribute("aria-expanded", "true");
  }
});
