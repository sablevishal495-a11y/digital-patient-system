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

const passwordForm = z.object({ username: z.string().trim().min(1), password: z.string().min(1) });
const codeForm = z.object({ code: z.string().regex(/^\d{6}$/) });

type Step = { name: "password" } | { name: "code"; setup?: { secret: string; qr_image: string } };

export function StaffLogin() {
  const t = useTranslations("login");
  const { error, busy, run, clearError } = useLoginStep();
  const [step, setStep] = useState<Step>({ name: "password" });
  const password = useForm({
    resolver: zodResolver(passwordForm),
    defaultValues: { username: "", password: "" },
  });
  const code = useForm({ resolver: zodResolver(codeForm), defaultValues: { code: "" } });

  const sendPassword = password.handleSubmit((body) =>
    run(async () => {
      const { next } = await read(api.POST("/api/v1/auth/login", { body }));
      // The password is not needed any more, so it does not stay in the form.
      password.resetField("password");
      if (next === "done") return leaveTo("/");
      if (next === "set_up_code") {
        const setup = await read(api.POST("/api/v1/auth/login/two-step-setup"));
        setStep({ name: "code", setup });
      } else {
        setStep({ name: "code" });
      }
    }),
  );

  const sendCode = code.handleSubmit((body) =>
    run(async () => {
      const isSetup = step.name === "code" && step.setup;
      try {
        await read(
          isSetup
            ? api.POST("/api/v1/auth/login/two-step-setup/confirm", { body })
            : api.POST("/api/v1/auth/login/code", { body }),
        );
        leaveTo("/");
      } catch (problem) {
        code.reset();
        if (problem instanceof ApiError && problem.code === "login_step_expired") {
          setStep({ name: "password" });
        }
        throw problem;
      }
    }),
  );

  if (step.name === "password") {
    return (
      <form onSubmit={sendPassword} noValidate className="grid gap-4">
        {error !== null && <ErrorMessage error={error} />}
        <Field
          label={t("username")}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          error={password.formState.errors.username && t("usernameMissing")}
          {...password.register("username")}
        />
        <Field
          label={t("password")}
          type="password"
          autoComplete="current-password"
          error={password.formState.errors.password && t("passwordMissing")}
          {...password.register("password")}
        />
        <Button type="submit" busy={busy}>
          {t("logIn")}
        </Button>
        <p className="text-soft text-sm">{t("lockWarning")}</p>
      </form>
    );
  }

  return (
    <form onSubmit={sendCode} noValidate className="grid gap-4">
      {step.setup && (
        <div className="grid gap-3">
          <h2 className="text-xl font-bold">{t("setupTitle")}</h2>
          <p>{t("setupText")}</p>
          {/* eslint-disable-next-line @next/next/no-img-element -- made for this login only */}
          <img src={step.setup.qr_image} alt={t("setupPicture")} className="w-52" />
          <p>
            {t("setupKey")} <code className="font-mono break-all">{step.setup.secret}</code>
          </p>
        </div>
      )}
      {error !== null && <ErrorMessage error={error} />}
      <Field
        label={t("code")}
        hint={t("codeHint")}
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        autoFocus
        error={code.formState.errors.code && t("sixDigits")}
        {...code.register("code")}
      />
      <Button type="submit" busy={busy}>
        {t("continue")}
      </Button>
      <Button
        look="quiet"
        onClick={() => {
          clearError();
          code.reset();
          setStep({ name: "password" });
        }}
      >
        {t("startAgain")}
      </Button>
    </form>
  );
}
