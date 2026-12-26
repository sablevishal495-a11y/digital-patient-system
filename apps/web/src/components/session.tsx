"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { ActivityClock } from "@/lib/activity-clock";
import { ApiError, createApi, type Api } from "@/lib/api";
import type { Me } from "@/lib/roles";

import { LockScreen } from "./lock-screen";

const CHECK_EVERY_MS = 2000;
const ACTIVITY_EVENTS = ["pointerdown", "keydown", "wheel", "touchstart"] as const;

interface Session {
  me: Me;
  api: Api;
}

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider above it");
  return session;
}

function newQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Answers stay in memory only, and are asked for again on each screen.
        staleTime: 0,
        gcTime: 0,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        retry: (count, error) => error instanceof ApiError && error.code === "network" && count < 1,
      },
    },
  });
}

/** Leaves by loading a fresh page, so nothing about a patient stays in the browser's memory. */
export function leaveTo(address: string) {
  window.location.replace(address);
}

export function SessionProvider({ me, children }: { me: Me; children: ReactNode }) {
  const router = useRouter();
  const [queryClient] = useState(newQueryClient);
  const [lockedHere, setLockedHere] = useState(false);
  const [clock] = useState(() => new ActivityClock());

  const lock = useCallback(() => {
    if (me.kind === "patient") {
      leaveTo("/login?as=patient&ended=1");
      return;
    }
    queryClient.clear();
    setLockedHere(true);
  }, [me.kind, queryClient]);

  const api = useMemo(
    () =>
      createApi({
        csrfToken: me.csrf_token,
        onRequest: () => clock.serverWasTold(),
        onLocked: lock,
        onSignedOut: () =>
          leaveTo(me.kind === "patient" ? "/login?as=patient&ended=1" : "/login?ended=1"),
      }),
    [clock, lock, me.csrf_token, me.kind],
  );

  const locked = me.locked || lockedHere;

  useEffect(() => {
    if (locked) return;
    clock.serverWasTold();

    function onActivity() {
      if (!clock.personIsHere()) return;
      // If this fails, the next real request shows the problem.
      api.POST("/api/v1/auth/activity").catch(() => undefined);
    }
    const timer = setInterval(() => {
      if (clock.idleMs() > me.idle_limit_seconds * 1000) lock();
    }, CHECK_EVERY_MS);
    for (const name of ACTIVITY_EVENTS) window.addEventListener(name, onActivity);
    return () => {
      clearInterval(timer);
      for (const name of ACTIVITY_EVENTS) window.removeEventListener(name, onActivity);
    };
  }, [api, clock, lock, locked, me.idle_limit_seconds]);

  const session = useMemo(() => ({ me, api }), [me, api]);

  return (
    <SessionContext value={session}>
      <QueryClientProvider client={queryClient}>
        {locked ? (
          <LockScreen
            onUnlocked={() => {
              setLockedHere(false);
              router.refresh();
            }}
          />
        ) : (
          children
        )}
      </QueryClientProvider>
    </SessionContext>
  );
}
