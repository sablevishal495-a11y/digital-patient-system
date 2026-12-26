import { expect, test } from "@playwright/test";

import en from "/repo/packages/i18n/en.json" with { type: "json" };

import { loginStaff, staff, stateFile } from "./helpers";

test.describe("an unattended screen", () => {
  test.use({ storageState: stateFile("medical_store") });

  test("locks, hides the page and opens with the password", async ({ page }) => {
    await page.clock.install();
    await page.goto("/medical-store");
    const title = page.getByRole("heading", { name: en.dashboards.medical_store.title });
    // The title comes with the page itself. This text appears only once the page is running.
    await expect(page.getByText(en.dashboards.medical_store.emptyTitle)).toBeVisible();
    await page.clock.fastForward("05:10");
    await expect(page.getByRole("button", { name: en.lock.unlock })).toBeVisible();
    await expect(title).toHaveCount(0);

    await page.getByLabel(en.lock.password).fill("wrong");
    await page.getByRole("button", { name: en.lock.unlock }).click();
    await expect(page.getByText(en.errors.invalid_credentials)).toBeVisible();
    await page.getByLabel(en.lock.password).fill(staff("store.sample").password);
    await page.getByRole("button", { name: en.lock.unlock }).click();
    await expect(title).toBeVisible();
  });
});

test("choosing a role, changing it, logging out, and the back button", async ({ page }) => {
  await loginStaff(page, "tworoles.sample");
  await expect(page).toHaveURL("/choose-role");
  await page.getByRole("button", { name: en.roles.ward_boy }).click();
  await expect(page).toHaveURL("/ward-boy");
  await page.getByRole("link", { name: en.chooseRole.change }).click();
  await page.getByRole("button", { name: en.roles.records_operator }).click();
  await expect(page).toHaveURL("/records");
  await expect(page.getByTestId("active-role")).toHaveText(en.roles.records_operator);

  await page.getByRole("button", { name: en.app.logOut }).click();
  await expect(page).toHaveURL("/login");
  await page.goBack();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByText(staff("tworoles.sample").name)).toHaveCount(0);
});

test("logging in with the keyboard only", async ({ page }) => {
  const person = staff("records.sample");
  await page.goto("/login");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: en.app.skip })).toBeFocused();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("tab", { name: en.login.staff })).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByLabel(en.login.phone)).toBeVisible();
  await page.keyboard.press("ArrowLeft");
  const username = page.getByLabel(en.login.username);
  while (!(await username.evaluate((el) => el === document.activeElement))) {
    await page.keyboard.press("Tab");
  }
  await page.keyboard.type(person.username);
  await page.keyboard.press("Tab");
  await page.keyboard.type(person.password);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL("/records");
});

test("empty and wrong logins explain what to do", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: en.login.logIn }).click();
  await expect(page.getByText(en.login.usernameMissing)).toBeVisible();
  await expect(page.getByLabel(en.login.username)).toBeFocused();
  await page.getByLabel(en.login.username).fill("nobody.sample");
  await page.getByLabel(en.login.password).fill("wrong");
  await page.getByRole("button", { name: en.login.logIn }).click();
  await expect(page.getByRole("alert").getByText(en.errors.invalid_credentials)).toBeVisible();
});

test("a lost connection is shown and nothing pretends to be saved", async ({ page, context }) => {
  await page.goto("/login");
  await page.getByLabel(en.login.username).fill("nobody.sample");
  await page.getByLabel(en.login.password).fill("wrong");
  await context.setOffline(true);
  await expect(page.getByText(en.app.offline)).toBeVisible();
  await page.getByRole("button", { name: en.login.logIn }).click();
  await expect(page.getByText(en.errors.network)).toBeVisible();
  await expect(page.getByLabel(en.login.username)).toHaveValue("nobody.sample");
  await context.setOffline(false);
  await expect(page.getByText(en.app.offline)).toHaveCount(0);
});

test("changing the language is remembered", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "मराठी" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "mr");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "mr");
  await expect(page.getByRole("button", { name: "मराठी" })).toHaveAttribute("aria-pressed", "true");
});

test("nothing personal is kept in browser storage", async ({ browser }) => {
  const context = await browser.newContext({ storageState: stateFile("patient") });
  const page = await context.newPage();
  await page.goto("/patient");
  await expect(page.getByText("SAMPLE").first()).toBeVisible();
  const kept = await page.evaluate(async () => ({
    local: localStorage.length,
    session: sessionStorage.length,
    databases: (await indexedDB.databases()).length,
    caches: (await caches.keys()).length,
    cookies: document.cookie,
  }));
  expect(kept).toEqual({ local: 0, session: 0, databases: 0, caches: 0, cookies: "" });
  await context.close();
});
