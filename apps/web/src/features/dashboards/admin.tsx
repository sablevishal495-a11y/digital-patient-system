"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";

import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { ErrorMessage, Loading } from "@/components/ui/states";
import { read } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

import { DashboardQuery, Facts } from "./dashboard-query";

export function AdminDashboard() {
  const t = useTranslations("dashboards.admin");
  const roles = useTranslations("roles");
  return (
    <>
      <DashboardQuery name="admin" load={(api) => api.GET("/api/v1/dashboards/admin")}>
        {(data) => (
          <Facts
            items={[
              [
                t("staff"),
                data.staff_by_role.map((r) => `${roles(r.role)}: ${r.people}`).join(", "),
              ],
              [t("departments"), data.departments],
              [t("wards"), data.wards],
              [t("beds"), data.beds],
            ]}
          />
        )}
      </DashboardQuery>
      <AuditLog />
    </>
  );
}

function AuditLog() {
  const t = useTranslations("audit");
  const roles = useTranslations("roles");
  const { api } = useSession();
  const query = useInfiniteQuery({
    queryKey: ["audit"],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) =>
      read(api.GET("/api/v1/audit-logs", { params: { query: { limit: 20, cursor: pageParam } } })),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });

  return (
    <section aria-labelledby="audit-title">
      <h2 id="audit-title" className="mb-1 text-xl font-bold">
        {t("title")}
      </h2>
      <p className="text-soft mb-3">{t("explain")}</p>
      {query.isPending && <Loading />}
      {query.isError && <ErrorMessage error={query.error} onRetry={() => query.refetch()} />}
      {query.data && (
        <>
          {/* Scrolls sideways inside its own box on small screens, also with the keyboard. */}
          <div tabIndex={0} role="region" aria-labelledby="audit-title" className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-ink border-b-2">
                  {(["time", "who", "role", "what", "result"] as const).map((column) => (
                    <th key={column} scope="col" className="py-2 pr-6">
                      {t(column)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {query.data.pages
                  .flatMap((page) => page.items)
                  .map((entry) => (
                    <tr key={entry.id} className="border-line border-b align-top">
                      <td className="py-2 pr-6 whitespace-nowrap">
                        {formatDateTime(entry.occurred_at)}
                      </td>
                      <td className="py-2 pr-6">{entry.actor ?? t("unknownPerson")}</td>
                      <td className="py-2 pr-6">
                        {entry.role ? roles(entry.role as "doctor") : "–"}
                      </td>
                      <td className="py-2 pr-6">
                        {t(`actions.${entry.action.replaceAll(".", "_") as "login"}`)}
                      </td>
                      <td className="py-2">{t(`outcomes.${entry.outcome as "success"}`)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          {query.hasNextPage && (
            <Button
              look="secondary"
              className="mt-4"
              busy={query.isFetchingNextPage}
              onClick={() => query.fetchNextPage()}
            >
              {t("older")}
            </Button>
          )}
        </>
      )}
    </section>
  );
}
