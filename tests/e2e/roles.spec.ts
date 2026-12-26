import { expect, test } from "@playwright/test";

import en from "/repo/packages/i18n/en.json" with { type: "json" };

import { PAGES, stateFile } from "./helpers";

for (const { role, path: ownPath, api: ownApi } of PAGES) {
  test.describe(role, () => {
    test.use({ storageState: stateFile(role) });

    test("reaches only their own dashboard", async ({ page }) => {
      for (const other of PAGES) {
        const response = await page.goto(other.path);
        const data = await page.request.get(`/api/v1/dashboards/${other.api}`);
        if (other.path === ownPath) {
          await expect(page.getByRole("heading", { level: 1 })).toHaveText(
            en.dashboards[role].title,
          );
          expect(data.status()).toBe(200);
        } else {
          await expect(page.getByRole("heading", { level: 1 })).toHaveText(en.noPermission.title);
          // The refused page's content must not even be in the HTML that was sent. The texts of
          // all pages are in the language file, so look for the folder and not for the words.
          const html = await response!.text();
          const folder = new RegExp(`<h1[^>]*>${en.dashboards[other.role].title}</h1>`);
          expect(html).not.toMatch(folder);
          expect(data.status()).toBe(403);
        }
      }
      await page.goto("/");
      await expect(page).toHaveURL(ownPath);
      expect((await page.request.get(`/api/v1/dashboards/${ownApi}`)).status()).toBe(200);
    });
  });
}

test("without a login every page leads to the login page", async ({ request }) => {
  for (const path of [...PAGES.map((p) => p.path), "/choose-role", "/"]) {
    const response = await request.get(path, { maxRedirects: 0 });
    expect(response.status(), path).toBe(307);
    expect(response.headers()["location"], path).toBe("/login");
  }
});
