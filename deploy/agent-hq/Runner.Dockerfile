FROM ghcr.io/agentes-chat/agentes@sha256:3c61292081484cbce5900579c1b749f4c0c3511fcfc6c865d629ae122b94fde2 AS app
FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
COPY --from=app /app/apps/web/dist/runner/agentes-runner.mjs /opt/runner.mjs
RUN mkdir /opt/cli && chown node:node /opt/cli
USER node
ENV HOME=/home/node DISABLE_AUTOUPDATER=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
RUN cd /opt/cli && npm install --no-audit --no-fund --ignore-scripts @openai/codex@0.179.0 @anthropic-ai/claude-code@2.1.353
ENV PATH=/opt/cli/node_modules/.bin:${PATH}
WORKDIR /home/node
RUN node /opt/cli/node_modules/@anthropic-ai/claude-code/install.cjs && codex --version && claude --version
# The slim runtime lacks a system CA bundle. Give native clients the pinned Node release's roots.
RUN node -p "require('node:tls').rootCertificates.join('\\n')" > /opt/cli/ca.pem && test -s /opt/cli/ca.pem
ENV SSL_CERT_FILE=/opt/cli/ca.pem
ENTRYPOINT ["node", "/opt/runner.mjs"]
CMD ["start"]
