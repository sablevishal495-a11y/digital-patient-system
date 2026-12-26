import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import en from "/repo/packages/i18n/en.json" with { type: "json" };
import hi from "/repo/packages/i18n/hi.json" with { type: "json" };
import mr from "/repo/packages/i18n/mr.json" with { type: "json" };

import { PAGES, stateFile, type Role } from "./helpers";

const TEXTS = { en, hi, mr };
const WIDTHS = [
  { name: "phone", width: 360, height: 740 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "laptop", width: 1366, height: 768 },
];
const SCREENS: { name: string; path: string; role?: Role }[] = [
  { name: "login-staff", path: "/login" },
  { name: "login-patient", path: "/login?as=patient" },
  { name: "no-permission", path: "/admin", role: "ward_boy" },
  { name: "not-found", path: "/nowhere" },
  ...PAGES.map(({ role, path }) => ({ name: path.slice(1), path, role })),
];

for (const screen of SCREENS) {
  for (const language of ["en", "hi", "mr"] as const) {
    test.describe(`${screen.name} in ${language}`, () => {
      if (screen.role) test.use({ storageState: stateFile(screen.role) });

      test("is accessible, translated and fits every screen size", async ({ page, context, baseURL }) => {
        const problems: string[] = [];
        page.on("console", (message) => {
          const expected = screen.name === "not-found" && message.text().includes("404");
          if (message.type() === "error" && !expected) problems.push(message.text());
        });
        page.on("pageerror", (error) => problems.push(error.message));
        await context.addCookies([
          { name: "dprs_language", value: language, url: baseURL!, secure: true },
        ]);

        await page.setViewportSize(WIDTHS[0]!);
        await page.goto(screen.path);
        await expect(page.getByRole("status")).toHaveCount(0);
        await expect(page.locator("html")).toHaveAttribute("lang", language);
        await expect(page.getByTestId("sample-banner")).toHaveText(TEXTS[language].app.sampleOnly);
        await page.evaluate(() => document.fonts.ready);

        for (const { name, width, height } of WIDTHS) {
          await page.setViewportSize({ width, height });
          const extra = await page.evaluate(
            () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
          );
          expect(extra, `${name}: the page must not scroll sideways`).toBeLessThanOrEqual(0);
          const result = await new AxeBuilder({ page })
            .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
            .analyze();
          expect(
            result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`),
            `${name}: accessibility`,
          ).toEqual([]);
          if (process.env.SHOTS) {
            await page.screenshot({
              path: `${process.env.SHOTS}/${screen.name}-${language}-${name}.png`,
            });
          }
        }
        expect(problems, "browser errors, including blocked scripts and styles").toEqual([]);
      });
    });
  }
}
