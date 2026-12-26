"use client";

import { useState } from "react";

/** Runs one step of a login form: one at a time, with its error kept for the page to show. */
export function useLoginStep() {
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function run(step: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await step();
    } catch (problem) {
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  return { error, busy, run, clearError: () => setError(null) };
}
