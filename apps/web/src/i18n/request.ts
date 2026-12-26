import { cookies } from "next/headers";
import { getRequestConfig } from "next-intl/server";

import en from "@dprs/i18n/en.json";
import hi from "@dprs/i18n/hi.json";
import mr from "@dprs/i18n/mr.json";

import { isLanguage, LANGUAGE_COOKIE } from "./config";

export default getRequestConfig(async () => {
  const chosen = (await cookies()).get(LANGUAGE_COOKIE)?.value;
  const locale = isLanguage(chosen) ? chosen : "en";
  return { locale, messages: { en, hi, mr }[locale], timeZone: "Asia/Kolkata" };
});
