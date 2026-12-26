import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { NurseDashboard } from "@/features/dashboards/nurse";

export default async function Page() {
  const t = await getTranslations("dashboards.nurse");
  return (
    <RolePage role="nurse">
      <RoleFolder role="nurse" title={t("title")}>
        <NurseDashboard />
      </RoleFolder>
    </RolePage>
  );
}
