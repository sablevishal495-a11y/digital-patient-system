# The image version must match @playwright/test in package.json.
FROM mcr.microsoft.com/playwright:v1.66.1-noble
WORKDIR /repo/tests/e2e
COPY tests/e2e/package.json tests/e2e/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY packages/i18n /repo/packages/i18n
COPY tests/e2e .
CMD ["npx", "playwright", "test"]
