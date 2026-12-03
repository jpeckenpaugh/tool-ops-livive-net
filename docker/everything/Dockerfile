# Everything MCP server, Streamable HTTP native transport (R-10.5, R-10.14).
# Upstream declares "node": ">=24"; the exact 2.4.0 release runs on the pinned
# node:20 base (verified in stage 10 and recorded in the summary). The digest is
# the local node:20-bookworm-slim image digest.
FROM node:20-bookworm-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0

ENV NODE_ENV=production \
    NPM_CONFIG_UPDATE_NOTIFIER=false \
    HOST=0.0.0.0 \
    PORT=3001

WORKDIR /app
COPY docker/everything/package.json ./package.json
RUN npm install --omit=dev --no-audit --no-fund

COPY docker/everything/healthcheck.mjs /usr/local/bin/mcp-healthcheck.mjs
RUN chmod 0755 /usr/local/bin/mcp-healthcheck.mjs

USER node
EXPOSE 3001
HEALTHCHECK --interval=5s --timeout=5s --start-period=10s --retries=20 \
  CMD ["node", "/usr/local/bin/mcp-healthcheck.mjs", "http://127.0.0.1:3001/mcp"]
CMD ["node", "/app/node_modules/@modelcontextprotocol/server-everything/dist/index.js", "streamableHttp"]
