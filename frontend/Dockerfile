FROM node:22-bookworm-slim
WORKDIR /app/frontend
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts ./
COPY src ./src
COPY scripts ./scripts
RUN npm run typecheck && npm run build \
    && mkdir -p node_modules/.vite-temp \
    && chown -R node:node node_modules/.vite-temp
ENV PAINTER_CONTAINER=1
USER node
EXPOSE 5173
CMD ["npm", "run", "preview"]
