import { expect, test } from "@playwright/test";

import en from "/repo/packages/i18n/en.json" with { type: "json" };

import { loginPatient, loginStaff, PAGES, patients, stateFile } from "./helpers";

for (const { role, path, user } of PAGES.filter((p) => p.role !== "patient")) {
  test(`${role} logs in and lands on their own page`, async ({ page }) => {
    await loginStaff(page, user);
    await expect(page).toHaveURL(path);
    await expect(page.getByTestId("active-role")).toHaveText(en.roles[role]);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(en.dashboards[role].title);
    await page.context().storageState({ path: stateFile(role) });
  });
}

test("two patients share one phone, and each PIN opens only its own record", async ({ browser }) => {
  const [asha, ramesh] = patients;
  expect(asha!.phone).toBe(ramesh!.phone);
  // One after the other: a new code for the same phone would confuse two logins at once.
  for (const [person, other] of [
    [ramesh!, asha!],
    [asha!, ramesh!],
  ] as const) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await loginPatient(page, person);
    await expect(page).toHaveURL("/patient");
    await expect(page.getByText(person.id)).toBeVisible();
    await expect(page.getByText(other.id)).toHaveCount(0);
    await expect(page.getByText(other.name)).toHaveCount(0);
    await context.storageState({ path: stateFile("patient") });
    await context.close();
  }
});
