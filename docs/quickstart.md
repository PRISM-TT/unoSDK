> Event runtime 2: follow [docker-submission.md](docker-submission.md) for mandatory image labels, UID, limits and preflight; [organizer RUNNING.md](../../UNO/RUNNING.md) defines current configurable setup and scoring. Older source-upload instructions below are historical.

# Quickstart: from fork to a submitted UNO agent

You submit an **executable agent**, not a weights file. It speaks
newline-JSON over stdin/stdout (see `protocol.md`), loads in ≤ 60 s, and
answers each decision in ≤ 5 s. Python is the default path; TypeScript is
covered in `typescript.md`.

## 1. Fork and run the default agent

```sh
git clone <your-fork-url> uno-agent && cd uno-agent
python3 tools/check.py --agent python
```

Expect `SMOKE PASSED (python): 8 checks`. That script drives the agent
through the whole protocol lifecycle -- initialize, TURN, AFTER_DRAW,
initial-colour choice, a kill-and-respawn restart, and game_over -- with no
dependencies beyond Python 3.11+ itself.

## 2. Edit the strategy

Open `src/strategy.py` and change `select_action(observation, agent_state)`:

```python
def select_action(observation, agent_state):
    legal = observation["legal_actions"]
    # your logic here; return (action_id, new_agent_state)
    return legal[0]["action_id"], agent_state
```

Rules inside `select_action`:

- Return one `action_id` from the current `legal_actions`. `a0` is always
  legal (it matches the organizer fallback in canonical order).
- `agent_state` is your optional JSON checkpoint (≤ 1 MiB). Return `None`
  (or the value you received) to keep the previous one. Process memory may
  vanish between turns: rebuild beliefs from `observation["history"]` plus
  this checkpoint.
- Never `print()` to stdout -- protocol replies only. Log to stderr.
- Never assume `h0..` / `a0..` ids persist past the current request.

The adapter (`src/uno_agent/adapter.py`) and entrypoint (`src/agent.py`)
need no changes.

## 3. Test

```sh
python3 tools/check.py --agent python     # fast lifecycle smoke test
python3 -m unittest discover -s tests     # full suite: lifecycle + compat
```

Then play real games with a separate UNO engine checkout
(see `local-testing.md`):

```sh
triad-uno validate-agent --cmd "python $PWD/src/agent.py" --games 3 --restart-test
```

Expect `VALIDATION PASSED` with zero fallbacks. The `--restart-test` flag
kills your process mid-game to prove your restart path works.

## 4. Build

```sh
docker build -t uno-agent:dev .
echo '{"type":"initialize","protocol_version":"1.0","request_id":"r0","game_id":"g","seat":0,"ruleset":"triad-uno-v1","config":{"max_turns":1000}}' \
  | docker run -i --rm uno-agent:dev python src/agent.py
```

Expect one `ready` line on stdout. If you added packages, pin them in
`requirements.txt` (or a lockfile) and install them in the `Dockerfile` at
build time -- evaluation has no network access.

## 5. Prepare a commit

```sh
python3 tools/check.py --agent python   # green
git add -A && git status                 # review exactly what ships
git commit -m "My UNO agent"
git push origin main
git rev-parse HEAD                       # full SHA: this is what you submit
```

Submit your **repository URL plus the full commit SHA** (see
`submission.md`). Organizers check out that exact revision, so push before
you submit and never rewrite the submitted commit.
