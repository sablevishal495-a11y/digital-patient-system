import { expect, it } from "vitest";

import { formatDate, formatDateTime } from "@/lib/format";

it("writes dates as 14 Jul 2026", () => {
  expect(formatDate("2026-07-14T06:00:00Z")).toBe("14 Jul 2026");
  expect(formatDate("2026-09-05T06:00:00Z")).toBe("5 Sep 2026");
});

it("shows India time, also when the day changes", () => {
  expect(formatDateTime("2026-12-31T18:29:00Z")).toBe("31 Dec 2026, 23:59");
  expect(formatDateTime("2026-12-31T18:30:00Z")).toBe("1 Jan 2027, 00:00");
});
