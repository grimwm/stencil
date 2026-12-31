FROM docker.io/library/node:26-alpine@sha256:01355dab29982267565decbea1a3aa4a033dc5ab3452ad4df1fe412562b4bbbf

# ESLint, installed at BUILD time at pinned versions.
RUN mkdir /lint && cd /lint && npm install --no-audit --no-fund --loglevel=error eslint@10.17.0 @eslint/js@10.0.1 globals@17.15.1
RUN echo '{}' > /lint/suppressions.json

COPY eslint.config.mjs /lint/eslint.config.mjs
COPY lint-node.sh /usr/local/bin/lint-node

ENV NO_COLOR=1 FORCE_COLOR=0
WORKDIR /workspace
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lint-node"]
