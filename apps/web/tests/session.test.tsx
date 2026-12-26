import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import en from "@dprs/i18n/en.json";

import { SessionProvider } from "@/components/session";
import type { Me } from "@/lib/roles";

const refresh = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const nurse: Me = {
  kind: "staff",
  display_name: "Test Nurse",
  hospital_name: "Test Hospital",
  roles: ["nurse"],
  active_role: "nurse",
  locked: false,
  idle_limit_seconds: 300,
  csrf_token: "token",
};

function open(me: Me) {
  return render(
    <NextIntlClientProvider locale="en" messages={en}>
      <SessionProvider me={me}>
        <p>Private page</p>
      </SessionProvider>
    </NextIntlClientProvider>,
  );
}
const wait = (seconds: number) => act(() => vi.advanceTimersByTime(seconds * 1000));

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("replaces the page with a lock screen when nobody uses it", () => {
  open(nurse);
  wait(299);
  expect(screen.queryByText("Private page")).not.toBeNull();
  wait(5);
  expect(screen.queryByText("Private page")).toBeNull();
  expect(screen.getByLabelText("Password")).toBeTruthy();
});

it("stays open while someone is typing, and tells the server", async () => {
  const fetch = vi.fn(async () => new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal(
    "Request",
    class {
      headers = new Headers();
      constructor(readonly url: string) {}
    },
  );
  open(nurse);
  for (let minute = 0; minute < 10; minute++) {
    wait(60);
    await act(async () => {
      fireEvent.keyDown(window, { key: "a" });
    });
  }
  expect(screen.queryByText("Private page")).not.toBeNull();
  expect(fetch).toHaveBeenCalledTimes(10);
});

it("shows only the lock screen when the server says the session is locked", () => {
  open({ ...nurse, locked: true });
  expect(screen.queryByText("Private page")).toBeNull();
  expect(screen.getByRole("button", { name: "Unlock" })).toBeTruthy();
});
