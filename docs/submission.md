> Event runtime 2: follow [docker-submission.md](docker-submission.md) for mandatory image labels, UID, limits and preflight; [organizer RUNNING.md](../../UNO/RUNNING.md) defines the four-player setup and scoring. Older source-upload instructions below are historical.

# Submission guide: URL + SHA, files, dependencies, packaging

## What you submit

Your **repository URL plus the full commit SHA** -- nothing else. Example:

```text
https://github.com/your-team/uno-agent
9f2c1a... (40 hex chars, from `git rev-parse HEAD`)
```

Organizers check out that exact revision and package it with the existing
submission pipeline. Push before you submit, and never rewrite, amend, or
delete the submitted commit: if the checkout fails, your entry is invalid.

## Required files at the archive root

The packaged checkout must contain, at the top level:

```text
submission.json   # game, protocol_version, entrypoint argv, execution cpu|gpu, language
Dockerfile        # builds the agent image
src/              # your code (entrypoint target lives here)
requirements.txt or uv.lock (plus a wheelhouse when Python packages are needed)
README.md
provenance.md     # libraries, models, data, attribution
weights/          # optional model files
```

`submission.json` example:

```json
{"game": "triad-uno-v1", "protocol_version": "1.0",
 "entrypoint": ["python", "src/agent.py"], "execution": "cpu",
 "language": "python", "models": []}
```

Rules: the entrypoint is an argument array whose file target must exist in
the archive (no shell snippets, no absolute host paths); upload limit 1.5 GiB
compressed and 1.5 GiB total uncompressed contents; unsafe paths (`..`, absolute) are rejected; team ownership comes
from your authenticated token, never from the archive.

## Dependencies and weights

- Declare everything your image needs. Python: `uv.lock` or
  `requirements.lock` plus a target-platform wheelhouse installed in the
  `Dockerfile` at build time. JavaScript:
  `package.json` plus lockfile with an `npm ci` build step.
- Standard-library-only starters need no install step (this repo's default).
- For offline builds, preload and pin the base images, export the runtime lock,
  and include every required wheel in the archive. The Dockerfile can install with
  `uv pip install --system --offline --no-index --find-links /wheels
  --require-hashes -r requirements.lock`.
- GPU agents set `"execution": "gpu"` and must import lazily with a CPU
  fallback; pin to a published CUDA image tested on the evaluation host.
- GPU models have a maximum 1 GiB per-agent VRAM admission allowance. The
  current container setup cannot enforce this as a hard VRAM cap, so keep the
  model's peak allocation at or below 1 GiB and leave room for CUDA overhead.
- Ship weights inside `weights/` and list each file in `submission.json`
  `models`. Never download weights at runtime -- evaluation has no network.

## Provenance

Fill in `provenance.md`: team, repo URL, commit SHA, language/framework,
every third-party library, every pretrained non-language model, external
data, and attribution for adapted code. The vendored protocol components
(`src/uno_agent/*` or `src/protocol.ts` + `src/schemas/*`) are pre-declared
in the template -- keep that section and its `VENDOR.json` revision record.

## How organizers package your checkout

Documented here so you can reproduce it exactly:

1. `git clone <your-url> submission && cd submission`.
2. `git checkout <your-full-sha>` (detached HEAD; fails closed on mismatch).
3. `git status --porcelain` must be empty -- the tree must equal the commit.
4. Verify the required files above exist at the archive root and
   `submission.json` passes the manifest checks (game, protocol version,
   entrypoint shape, execution, language).
5. Zip/tar the tree (excluding `.git/`) and feed it to the existing
   submission pipeline: safe extraction, manifest checks, disposable image
   build, handshake, decision fixtures, baseline games with zero fallbacks,
   restart test, resource checks.
6. The built image digest is recorded; final entries are never rebuilt.

There is no automatic GitHub ingestion: no app to install, no webhook to
configure. The URL + SHA you submit is the entire integration.

## Versions and freeze

Revise freely during development; designate a validated version final when
told how. At the deadline the freeze keeps your designated valid version,
else your latest valid pre-deadline version. A fully received pre-deadline
upload that later passes still qualifies. After the freeze, no replacement
code or weights -- and a failed new upload never destroys your older valid
version.

## Resource and size checks

Run `uv run --locked python tools/check_submission_size.py` during development and
`uv run --locked python tools/check_submission_size.py --revision HEAD --image YOUR_IMAGE`
before submitting. RAM and GPU VRAM are each limited to 1 GiB; source and image
size are each limited to 1.5 GiB. See [resource limits](resource-limits.md).
