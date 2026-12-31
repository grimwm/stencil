FROM docker.io/library/node:26-alpine@sha256:01355dab29982267565decbea1a3aa4a033dc5ab3452ad4df1fe412562b4bbbf

# html-validate, installed at BUILD time at a pinned version.
RUN npm install --global --no-audit --no-fund --loglevel=error html-validate@11.18.0

COPY lint-html.sh /usr/local/bin/lint-html

ENV NO_COLOR=1 FORCE_COLOR=0 NPM_CONFIG_UPDATE_NOTIFIER=false
WORKDIR /workspace
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lint-html"]
