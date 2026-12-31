FROM docker.io/library/node:26-alpine@sha256:01355dab29982267565decbea1a3aa4a033dc5ab3452ad4df1fe412562b4bbbf

# The app is mounted here when the container runs. Add dependencies by
# extending this stack and installing them in your own Dockerfile.
WORKDIR /app
ENV PORT=3000 NODE_ENV=development NPM_CONFIG_UPDATE_NOTIFIER=false
CMD ["node", "server.js"]
