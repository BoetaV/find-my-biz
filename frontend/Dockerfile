FROM node:22-slim AS build
WORKDIR /srv
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Fixed into the build: the API proxy target, the public address for link previews, and whether
# translations that nobody has checked yet can be seen.
ARG API_URL
ARG SITE_URL
ARG PREVIEW_LANGUAGES
ENV API_URL=$API_URL SITE_URL=$SITE_URL PREVIEW_LANGUAGES=$PREVIEW_LANGUAGES
RUN npm run build

FROM node:22-slim
WORKDIR /srv
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /srv/.next/standalone ./
COPY --from=build --chown=node:node /srv/.next/static ./.next/static
COPY --from=build --chown=node:node /srv/public ./public
USER node
CMD ["node", "server.js"]
