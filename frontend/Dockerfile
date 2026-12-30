FROM node:20-alpine AS builder

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install

COPY frontend/ .
RUN npm run build

FROM node:20-alpine AS scanner-builder

WORKDIR /scanner

COPY scanner/package.json scanner/package-lock.json* ./
RUN npm install

COPY scanner/ .
RUN npm run build

FROM nginx:1.27-alpine

COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
COPY --from=scanner-builder /scanner/dist /usr/share/nginx/html/scanner

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
