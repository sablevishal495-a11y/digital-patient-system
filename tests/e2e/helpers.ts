import { createHmac } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";

import { expect, type Page } from "@playwright/test";

export type Role =
  | "ward_boy"
  | "records_operator"
  | "doctor"
  | "nurse"
  | "medical_store"
  | "admin"
  | "patient";

interface Staff {
  username: string;
  password: string;
  name: string;
  roles: Role[];
  two_step_secret: string | null;
}
interface Patient {
  id: string;
  name: string;
  phone: string;
  pin: string;
}

const people = JSON.parse(readFileSync(process.env.CREDENTIALS_FILE!, "utf8")) as {
  staff: Staff[];
  patients: Patient[];
};
export const patients = people.patients;
export const staff = (username: string) => people.staff.find((s) => s.username === username)!;

/** Role, page, user name in the demo data, and the start of the API path. */
export const PAGES: { role: Role; path: string; user: string; api: string }[] = [
  { role: "ward_boy", path: "/ward-boy", user: "ward.sample", api: "ward-boy" },
  { role: "records_operator", path: "/records", user: "records.sample", api: "records-operator" },
  { role: "doctor", path: "/doctor", user: "doctor.sample", api: "doctor" },
  { role: "nurse", path: "/nurse", user: "nurse.sample", api: "nurse" },
  { role: "medical_store", path: "/medical-store", user: "store.sample", api: "medical-store" },
  { role: "admin", path: "/admin", user: "admin.sample", api: "admin" },
  { role: "patient", path: "/patient", user: "", api: "patient" },
];

export const stateFile = (role: Role) => `/tmp/state/${role}.json`;

/** The code an authenticator app would show (RFC 6238). */
export function twoStepCode(secret: string, at = Date.now()): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret].map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 30_000)));
  const digest = createHmac("sha1", key).update(counter).digest();
  const start = digest[19]! & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

export async function loginStaff(page: Page, username: string) {
  const person = staff(username);
  await page.goto("/login");
  await page.getByLabel("Username").fill(person.username);
  await page.getByLabel("Password").fill(person.password);
  await page.getByRole("button", { name: "Log in" }).click();
  if (person.two_step_secret) {
    await page.getByLabel("6-digit code").fill(twoStepCode(person.two_step_secret));
    await page.getByRole("button", { name: "Continue" }).click();
  }
}

function sentCodes(phone: string): string[] {
  const outbox = process.env.OTP_OUTBOX!;
  if (!existsSync(outbox)) return []; // no code has been sent yet
  return readFileSync(outbox, "utf8")
    .split("\n")
    .filter((line) => line.includes(phone));
}

export async function loginPatient(page: Page, patient: Patient) {
  await page.goto("/login?as=patient");
  await page.getByLabel("Mobile number").fill(patient.phone);
  const before = sentCodes(patient.phone).length;
  await page.getByRole("button", { name: "Send code" }).click();
  await expect.poll(() => sentCodes(patient.phone).length).toBeGreaterThan(before);
  const code = sentCodes(patient.phone).at(-1)!.trim().split(/\s+/).at(-1)!;
  await page.getByLabel("Code from the message").fill(code);
  await page.getByLabel("Your own PIN").fill(patient.pin);
  await page.getByRole("button", { name: "Log in" }).click();
}
