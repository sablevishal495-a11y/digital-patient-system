import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { LoginFolder } from "@/features/login/login-folder";
import { homeFor } from "@/lib/roles";
import { getHospitalName, getMe } from "@/lib/server-session";

interface Props {
  searchParams: Promise<{ as?: string; ended?: string }>;
}

export default async function LoginPage({ searchParams }: Props) {
  const me = await getMe().catch(() => null);
  if (me) redirect(homeFor(me));
  const { as, ended } = await searchParams;
  const t = await getTranslations("login");
  const hospital = await getHospitalName();
  return (
    <div className="mx-auto max-w-md">
      <h1 className="mb-5 text-2xl font-bold">{hospital ?? t("title")}</h1>
      {ended && (
        <p role="status" className="border-brand mb-5 border-l-4 bg-white px-4 py-3 font-semibold">
          {t("ended")}
        </p>
      )}
      <LoginFolder startWith={as === "patient" ? "patient" : "staff"} />
    </div>
  );
}
