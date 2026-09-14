# UNO JavaScript starter (Triad UNO v1)

JavaScript submission for the Triad UNO v1 event (protocol 1.0), running on
Node with the standard library only. This is the complete submission
alternative from the unoSDK `templates/javascript/` directory, copied over
the repository root -- swap instructions live in `docs/javascript.md` of the
SDK repository.

- `src/agent.js` — entrypoint (`node src/agent.js`) plus
  `selectAction(observation, agentState)`: **edit this function** to change
  how moves are picked. It chooses a playable action when one exists, else
  the first legal action.
- `src/protocol.js` — vendored protocol helpers (message validation,
  builders, 4 MiB / 1 MiB bounds).
- `src/schemas/` — vendored wire schemas; `src/VENDOR.json` records the
  organizer revision they were taken from.

Run the lifecycle smoke check with plain Python 3 (no dependencies):

```sh
python3 tools/check.py --agent js --agent-path src/agent.js --cwd .
```

Then validate real games with a UNO engine checkout:

```sh
triad-uno validate-agent --cmd "node $PWD/src/agent.js" --games 3 --restart-test
```

Protocol notes: stdout carries replies only (log to stderr), echo every
`request_id` exactly, answer from the current `legal_actions` (`a0` is
always safe), keep checkpoints JSON under 1 MiB, and stay correct after a
restart -- rebuild from `observation.history` plus your checkpoint.
