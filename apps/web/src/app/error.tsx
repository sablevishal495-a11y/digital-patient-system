"use client";

import { ErrorMessage } from "@/components/ui/states";
import { ApiError } from "@/lib/api";

export default function ErrorPage() {
  return (
    <ErrorMessage
      error={new ApiError("service_unavailable")}
      onRetry={() => window.location.reload()}
    />
  );
}
