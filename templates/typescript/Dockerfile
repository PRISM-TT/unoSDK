# unoSDK TypeScript submission image (CPU, Node standard library only).
#
# No build step: the starter uses erasable-syntax TypeScript, which Node
# strips at load time (>= 22.18; pinned below). No dependencies to install.
FROM node:24-slim

WORKDIR /app

COPY src/ ./src/
COPY submission.json package.json ./

USER node

# The organizer overrides the command with submission.json's entrypoint.
CMD ["node", "src/agent.ts"]
