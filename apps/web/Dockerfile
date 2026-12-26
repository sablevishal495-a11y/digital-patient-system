# Build from the repository root: docker build -f apps/web/Dockerfile .
FROM node:24-slim AS deps
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/i18n/package.json packages/i18n/
RUN npm ci --no-audit --no-fund

FROM deps AS source
COPY packages packages
COPY apps/api/openapi.json apps/api/openapi.json
COPY apps/api/app/core/errors.py apps/api/app/core/errors.py
COPY apps/web apps/web
WORKDIR /repo/apps/web

FROM source AS checks
# Fails when the committed API types do not match the API description.
CMD ["sh", "-c", "cp src/lib/api-types.d.ts /tmp/saved.d.ts && npm run -s types && diff -q /tmp/saved.d.ts src/lib/api-types.d.ts && npm run -s format:check && npm run -s lint && npm run -s typecheck && npm test"]

FROM source AS build
RUN npm run build

FROM node:24-slim AS runtime
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
WORKDIR /repo
COPY --from=build /repo/apps/web/.next/standalone ./
COPY --from=build /repo/apps/web/.next/static apps/web/.next/static
USER node
CMD ["node", "apps/web/server.js"]
