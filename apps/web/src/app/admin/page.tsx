import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { AdminDashboard } from "@/features/dashboards/admin";

export default async function Page() {
  const t = await getTranslations("dashboards.admin");
  return (
    <RolePage role="admin">
      <RoleFolder role="admin" title={t("title")}>
        <AdminDashboard />
      </RoleFolder>
    </RolePage>
  );
}
