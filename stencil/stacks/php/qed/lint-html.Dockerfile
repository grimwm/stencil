FROM docker.io/library/node:22-alpine

# html-validate, installed at BUILD time at a pinned version.
RUN npm install --global --no-audit --no-fund --loglevel=error html-validate@11.18.0

COPY lint-html.sh /usr/local/bin/lint-html
RUN chmod +x /usr/local/bin/lint-html

ENV NO_COLOR=1 FORCE_COLOR=0 NPM_CONFIG_UPDATE_NOTIFIER=false
WORKDIR /workspace
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lint-html"]
