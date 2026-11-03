FROM node:26-alpine

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

EXPOSE 5173
# --host: listen on all interfaces, not just the container's localhost.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
