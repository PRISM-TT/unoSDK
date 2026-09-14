# unoSDK JavaScript submission image (CPU, Node standard library only).
FROM node:20-slim

WORKDIR /app

COPY src/ ./src/
COPY submission.json package.json ./

# No third-party dependencies: the starter uses the Node standard library only.
# If your strategy needs packages, add them to package.json with a lockfile
# and run `npm ci --omit=dev` here at build time (no network at evaluation).

USER node

# The organizer overrides the command with submission.json's entrypoint.
CMD ["node", "src/agent.js"]
