FROM node:24-alpine AS build
RUN --mount=type=bind,target=/src --mount=type=tmpfs,target=/build --mount=type=secret,id=ca,target=/etc/ca-bundle.pem \
    set -e; if test -f /etc/ca-bundle.pem; then export NODE_EXTRA_CA_CERTS=/etc/ca-bundle.pem; fi; \
    cp -R /src/. /build/ && cd /build && npm ci --cache /build/npm-cache --no-audit && npm run build && cp -R dist /output
FROM nginxinc/nginx-unprivileged:alpine-slim
COPY --chmod=644 nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /output /usr/share/nginx/html
