import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import en from "@dprs/i18n/en.json";
import hi from "@dprs/i18n/hi.json";
import mr from "@dprs/i18n/mr.json";

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): Map<string, string> {
  const all = new Map<string, string>();
  for (const [key, value] of Object.entries(tree)) {
    if (typeof value === "string") all.set(prefix + key, value);
    else for (const [k, v] of flatten(value, `${prefix}${key}.`)) all.set(k, v);
  }
  return all;
}

const english = flatten(en);
const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

describe.each([
  ["Hindi", flatten(hi)],
  ["Marathi", flatten(mr)],
])("%s", (_, other) => {
  it("has exactly the same entries as English", () => {
    expect([...other.keys()].sort()).toEqual([...english.keys()].sort());
  });
  it("keeps every placeholder", () => {
    for (const [key, text] of english) {
      expect(placeholders(other.get(key) ?? ""), key).toEqual(placeholders(text));
    }
  });
  it("is translated, not copied from English", () => {
    for (const [key, text] of other) expect(text, key).toMatch(/[\u0900-\u097F]/);
  });
  it("uses ordinary digits, so numbers look the same everywhere", () => {
    for (const [key, text] of other) expect(text, key).not.toMatch(/[\u0966-\u096F]/);
  });
});

it("has a text for every error the API can send", () => {
  const source = readFileSync(
    path.join(import.meta.dirname, "../../api/app/core/errors.py"),
    "utf8",
  );
  const codes = [...source.matchAll(/^ {4}"(\w+)": \(\d{3},/gm)].map((match) => match[1]);
  expect(codes.length).toBeGreaterThan(10);
  expect(Object.keys(en.errors).sort()).toEqual([...codes, "network"].sort());
});
