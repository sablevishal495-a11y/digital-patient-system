import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { RecordsDashboard } from "@/features/dashboards/records";

export default async function Page() {
  const t = await getTranslations("dashboards.records_operator");
  return (
    <RolePage role="records_operator">
      <RoleFolder role="records_operator" title={t("title")}>
        <RecordsDashboard />
      </RoleFolder>
    </RolePage>
  );
}
