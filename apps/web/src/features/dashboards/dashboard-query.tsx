"use client";

import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { useSession } from "@/components/session";
import { ErrorMessage, Loading } from "@/components/ui/states";
import { read, type Api } from "@/lib/api";

interface Props<T> {
  name: string;
  load: (api: Api) => Promise<{ data?: T }>;
  children: (data: T) => ReactNode;
}

/** Loads one screen's data, with the loading and error states every screen needs. */
export function DashboardQuery<T>({ name, load, children }: Props<T>) {
  const { api } = useSession();
  const query = useQuery({ queryKey: [name], queryFn: () => read(load(api)) });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />;
  return children(query.data);
}

/** A short list of facts, such as "Departments: General Medicine, Orthopaedics". */
export function Facts({ items }: { items: [label: string, value: ReactNode][] }) {
  return (
    <dl className="mb-6 grid gap-x-8 gap-y-3 sm:grid-cols-[max-content_1fr]">
      {items.map(([label, value]) => (
        <div key={label} className="sm:contents">
          <dt className="text-soft">{label}</dt>
          <dd className="font-semibold">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
