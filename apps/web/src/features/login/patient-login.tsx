"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { leaveTo } from "@/components/session";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ErrorMessage } from "@/components/ui/states";
import { ApiError, createApi, read } from "@/lib/api";

import { useLoginStep } from "./use-login-step";

const api = createApi();

const phoneForm = z.object({
  phone: z
    .string()
    .transform((value) => value.replace(/[\s()-]/g, ""))
    .pipe(z.string().regex(/^(\+?91|0)?\d{10}$/)),
});
const sixDigits = z.string().regex(/^\d{6}$/);
const codeForm = z.object({ otp: sixDigits, pin: sixDigits });

/** Phone, then a one-time code and the person's own PIN, because families share phones. */
export function PatientLogin() {
  const t = useTranslations("login");
  const { error, busy, run, clearError } = useLoginStep();
  const [codeSent, setCodeSent] = useState(false);
  const phone = useForm({ resolver: zodResolver(phoneForm), defaultValues: { phone: "" } });
  const code = useForm({ resolver: zodResolver(codeForm), defaultValues: { otp: "", pin: "" } });

  function startAgain() {
    code.reset();
    setCodeSent(false);
  }

  const sendPhone = phone.handleSubmit((body) =>
    run(async () => {
      await read(api.POST("/api/v1/auth/patient/otp", { body }));
      setCodeSent(true);
    }),
  );

  const sendCode = code.handleSubmit((body) =>
    run(async () => {
      try {
        await read(api.POST("/api/v1/auth/patient/login", { body }));
        leaveTo("/");
      } catch (problem) {
        code.resetField("pin");
        if (problem instanceof ApiError && problem.code === "login_step_expired") startAgain();
        throw problem;
      }
    }),
  );

  if (!codeSent) {
    return (
      <form onSubmit={sendPhone} noValidate className="grid gap-4">
        {error !== null && <ErrorMessage error={error} />}
        <Field
          label={t("phone")}
          hint={t("phoneHint")}
          type="tel"
          autoComplete="tel"
          error={phone.formState.errors.phone && t("phoneWrong")}
          {...phone.register("phone")}
        />
        <Button type="submit" busy={busy}>
          {t("sendCode")}
        </Button>
      </form>
    );
  }

  return (
    <form onSubmit={sendCode} noValidate className="grid gap-4">
      <p role="status">{t("codeSent")}</p>
      {error !== null && <ErrorMessage error={error} />}
      <Field
        label={t("otp")}
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        autoFocus
        error={code.formState.errors.otp && t("sixDigits")}
        {...code.register("otp")}
      />
      <Field
        label={t("pin")}
        hint={t("pinHint")}
        type="password"
        inputMode="numeric"
        // The phone may be shared, so the browser should not offer to remember the PIN.
        autoComplete="off"
        maxLength={6}
        error={code.formState.errors.pin && t("sixDigits")}
        {...code.register("pin")}
      />
      <Button type="submit" busy={busy}>
        {t("logIn")}
      </Button>
      <Button
        look="quiet"
        onClick={() => {
          clearError();
          startAgain();
        }}
      >
        {t("otherPhone")}
      </Button>
    </form>
  );
}
