FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=ca,target=/etc/ca-bundle.pem if test -f /etc/ca-bundle.pem; then export NODE_EXTRA_CA_CERTS=/etc/ca-bundle.pem; fi; npm ci
COPY . .
RUN npm run build
FROM nginxinc/nginx-unprivileged:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
