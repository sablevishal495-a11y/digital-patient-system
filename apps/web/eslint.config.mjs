import coreWebVitals from "eslint-config-next/core-web-vitals";
import typescript from "eslint-config-next/typescript";

const config = [
  ...coreWebVitals,
  ...typescript,
  { settings: { react: { version: "19" } } },
  { ignores: [".next/**", "next-env.d.ts", "src/lib/api-types.d.ts"] },
];
export default config;
