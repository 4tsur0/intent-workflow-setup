# syntax=docker/dockerfile:1
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends \
    bubblewrap ca-certificates git minisign python3 tini tmux \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/kit
COPY runtime/package*.json runtime/
RUN npm ci --prefix runtime --ignore-scripts --omit=dev --no-audit --no-fund \
    && node runtime/node_modules/@anthropic-ai/claude-code/install.cjs \
    && runtime/node_modules/.bin/codex --version \
    && runtime/node_modules/.bin/claude --version
COPY compose.yaml ./
COPY runtime/launch.py runtime/Dockerfile runtime/images.lock.env runtime/
COPY runtime/policy runtime/policy
COPY config/review-policy.json config/review-policy.json
COPY config/tooling config/tooling
COPY scripts/handoff.py scripts/tool_catalog.py scripts/
COPY skills skills
ENV PATH="/opt/kit/runtime/node_modules/.bin:${PATH}" ENABLE_LSP_TOOL=0 \
    HOME=/state CODEX_HOME=/state/codex CLAUDE_CONFIG_DIR=/state/claude \
    DISABLE_AUTOUPDATER=1 DISABLE_INSTALLATION_CHECKS=1
RUN install -d -o node -g node -m 0700 /state /state/codex /state/claude /review-cwd
USER node
WORKDIR /review-cwd
ENTRYPOINT ["/usr/bin/tini", "--", "python3", "/opt/kit/runtime/launch.py"]
CMD ["doctor"]
