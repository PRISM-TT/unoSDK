> Event runtime 2: follow [docker-submission.md](docker-submission.md) for mandatory image labels, UID, limits and preflight; [organizer RUNNING.md](../../UNO/RUNNING.md) defines current configurable setup and scoring. Older source-upload instructions below are historical.

# Local testing: engine checkout, validation, restarts, full games

The fast checks in this repo (`tools/check.py`, `python3 -m unittest`)
prove your protocol handling. Real games need the separate organizer engine
checkout. Install it once, then validate, exercise restarts, and run games.

## 1. Install a separate UNO checkout

```sh
git clone <uno-engine-url> UNO && cd UNO
uv sync --group dev            # or: python3 -m venv .venv && pip install -e .
uv run triad-uno play --seed 1 --games 3
```

You should see three completed games with placements and turn counts. Keep
this checkout outside your submission: your agent must run without it (it
runs at evaluation with no network and no sibling repositories).

## 2. Validate your agent

From the UNO checkout, point at your agent command:

```sh
# Python starter (from your submission repo root):
triad-uno validate-agent --cmd "python $PWD/src/agent.py" --games 3 --restart-test

# TypeScript starter after the root swap (see typescript.md):
triad-uno validate-agent --cmd "node $PWD/src/agent.ts" --games 3 --restart-test
```

This checks the handshake, every response (request-id echo, legal action,
checkpoint bound), full games against heuristic baselines, and a mid-game
kill. Expect `VALIDATION PASSED` with `fallbacks=0`. Any fault or fallback
fails validation; the injected restart is reported separately as
`restarts=N (injected=N)` and is not a failure. Increase coverage with
`--games 10 --seats 0,1,2,3` once the basics pass.

## 3. Exercise restarts deliberately

Restarts are part of the contract, not an edge case. Beyond
`--restart-test`:

- Kill the agent yourself mid-game (e.g. `kill -9` the child) while running
  `triad-uno match`, and confirm the game still completes with no fallbacks.
- Diff behaviour with and without process memory: run once normally, then
  force a restart every few turns and compare decisions on identical seeds.
  Any divergence is a restart bug -- usually a checkpoint that forgot
  something the history already contains.
- Return an oversized checkpoint once on purpose and confirm the organizer
  rejects that single response without poisoning later turns.

## 4. Run full and mixed games

```sh
# all four seats as your agent, one game:
triad-uno match --cmd "python $PWD/src/agent.py" --seats 0,1,2,3 --games 2

# mixed Python + TypeScript match (start from the TS-swapped root for seats 1,3):
triad-uno match --cmd "python $PWD/src/agent.py" --seats 0,2 --games 2
triad-uno match --cmd "node $PWD/src/agent.ts" --seats 1,3 --games 2
```

Every seat, every game: require zero unexpected faults and zero fallbacks.
Watch `latency_mean/max` -- the 5 s budget includes delivery and parsing, so
keep per-decision work small and preload everything at `initialize`.

## 5. Train and measure

Use the engine's in-process simulator for bulk self-play (your strategy
function can be imported there), and the benchmark harness for strength
measurement once your agent is stable. Record the seeds, commands, and
engine revision with every result so runs are reproducible.
