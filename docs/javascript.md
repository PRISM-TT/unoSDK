# JavaScript setup: swap the Python starter for the Node one

The JavaScript alternative is a complete submission under
`templates/javascript/`. It implements the same protocol with the Node
standard library only: no `npm install` needed. No initializer or generator
is required -- you replace the corresponding root files by hand.

## 1. Replace the root files

From the repository root, copy the template over the Python files:

```sh
cp templates/javascript/submission.json submission.json
cp templates/javascript/Dockerfile Dockerfile
cp templates/javascript/package.json package.json
cp templates/javascript/README.md README.md
cp templates/javascript/provenance.md provenance.md
cp templates/javascript/src/agent.js src/agent.js
cp templates/javascript/src/protocol.js src/protocol.js
mkdir -p src/schemas
cp templates/javascript/src/schemas/*.json src/schemas/
cp templates/javascript/src/VENDOR.json src/VENDOR.json
rm -f requirements.txt src/strategy.py src/agent.py \
      src/uno_agent/adapter.py src/uno_agent/protocol.py
rm -rf src/uno_agent  # replaced by src/protocol.js
git status             # review: src/ holds agent.js + protocol.js + schemas/
```

After the swap, the root layout is the JS submission:

```text
submission.json   # entrypoint ["node", "src/agent.js"], language javascript
Dockerfile        # node:20-slim image
package.json      # no dependencies
README.md         # JS agent readme (replaces the Python one)
src/agent.js      # entrypoint + selectAction
src/protocol.js   # vendored protocol helpers
src/schemas/      # vendored wire schemas
src/VENDOR.json   # source revision record
provenance.md
```

Keep `docs/`, `tests/`, and `tools/` -- they cover both languages.

## 2. Edit the strategy

Open `src/agent.js` and change
`selectAction(observation, agentState)`:

```js
function selectAction(observation, agentState) {
  const legal = observation.legal_actions || [];
  // your logic here; return { action_id, agentState }
  return { action_id: legal[0].action_id, agentState: agentState ?? null };
}
```

It is exported (`module.exports = { selectAction }`) so tests and harnesses
can call it directly. The adapter loop at the bottom of the file handles
initialization, request IDs, JSON serialization, flushing, checkpoints,
terminal acknowledgements, and stderr logging -- stdout stays protocol-only.

## 3. Run the equivalent checks

```sh
node --version                        # need Node 18+
python3 tools/check.py --agent js     # fast lifecycle smoke test (8 checks)
python3 -m unittest discover -s tests # full suite incl. test_js_agent
```

`tools/check.py --agent js` drives `templates/javascript/src/agent.js`. Once
you have replaced the root files as above, check the swapped layout instead:

```sh
python3 tools/check.py --agent js --agent-path src/agent.js --cwd .
```

Then play real games with a UNO checkout (`local-testing.md`):

```sh
triad-uno validate-agent --cmd "node $PWD/src/agent.js" --games 3 --restart-test
```

Expect `VALIDATION PASSED` with zero fallbacks.

## 4. Build and submit

```sh
docker build -t uno-agent-js:dev .
echo '{"type":"initialize","protocol_version":"1.0","request_id":"r0","game_id":"g","seat":2,"ruleset":"triad-uno-v1","config":{"max_turns":1000}}' \
  | docker run -i --rm uno-agent-js:dev node src/agent.js
```

Expect one `ready` line. Prepare the commit and submit the repository URL
plus full commit SHA exactly as in `submission.md`.
