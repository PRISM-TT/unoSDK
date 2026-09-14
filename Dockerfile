# unoSDK Python submission image (CPU, standard library only).
FROM python:3.11-slim

WORKDIR /app

COPY src/ ./src/
COPY submission.json ./

# No third-party dependencies: the starter uses the standard library only.
# Add a lockfile and install step here if your strategy needs packages.

RUN useradd -m -u 65532 appuser && chown -R appuser:appuser /app
USER 65532:65532

# The organizer overrides the command with submission.json's entrypoint.
CMD ["python", "src/agent.py"]
