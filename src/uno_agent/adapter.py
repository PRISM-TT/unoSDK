"""Newline-JSON lifecycle adapter for the unoSDK Python starter.

Standard library only. Handles:

- initialization (``initialize`` -> ``ready``),
- request-id echoing on every reply,
- JSON serialization plus stdout flushing (stdout is protocol-only),
- checkpoint pass-through with the 1 MiB bound,
- terminal acknowledgement (``game_over`` -> ``done``),
- stderr-only diagnostics via :func:`log`.

Your code goes in ``select_action`` (see ``strategy.py``). You do not need to
edit this file.
"""

from __future__ import annotations

import json
import sys
import traceback

from uno_agent import protocol


def log(*parts) -> None:
    """Write diagnostics to stderr. Never print() to stdout: it is protocol-only."""
    print(*parts, file=sys.stderr, flush=True)


def _send(msg: dict) -> None:
    sys.stdout.write(protocol.dumps_line(msg) + "\n")
    sys.stdout.flush()


def run_agent(select_action, on_initialize=None, on_game_over=None) -> None:
    """Run the agent loop until ``game_over``.

    ``select_action(observation, agent_state)`` must return
    ``(action_id, new_agent_state)`` where ``action_id`` is one of the current
    request's ``legal_actions`` and ``new_agent_state`` is a JSON value of at
    most 1 MiB (or ``None`` to keep the previous checkpoint).
    """
    stdin = sys.stdin
    for raw in stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            log("agent: ignoring non-JSON input line")
            continue
        err = protocol.validate_organizer_message(msg)
        if err is not None:
            log(f"agent: invalid organizer message: {err}")
            continue
        mtype = msg["type"]
        if mtype == "initialize":
            try:
                state = (on_initialize(msg["game_id"], msg["seat"], msg.get("config", {}))
                         if on_initialize is not None else None)
            except Exception:  # noqa: BLE001 - crash loudly; the organizer restarts us
                traceback.print_exc(file=sys.stderr)
                sys.exit(1)
            if state is not None and not protocol.is_checkpoint_ok(state):
                log("agent: initial checkpoint oversized; sending null")
                state = None
            _send(protocol.build_ready(msg["request_id"], state))
        elif mtype == "act":
            try:
                action_id, new_state = select_action(
                    msg["observation"], msg.get("agent_state"))
            except Exception:  # noqa: BLE001 - crash loudly; the organizer falls back
                traceback.print_exc(file=sys.stderr)
                sys.exit(1)
            if not isinstance(action_id, str):
                log("agent: select_action must return a string action_id")
                sys.exit(1)
            if new_state is not None and not protocol.is_checkpoint_ok(new_state):
                log("agent: checkpoint exceeds 1 MiB; failing this response")
                sys.exit(1)
            _send(protocol.build_action(msg["request_id"], action_id, new_state))
        elif mtype == "game_over":
            if on_game_over is not None:
                try:
                    on_game_over(msg["outcome"], msg.get("final_observation", {}),
                                 msg.get("agent_state"))
                except Exception:  # noqa: BLE001 - terminal hook must not hang teardown
                    traceback.print_exc(file=sys.stderr)
                    sys.exit(1)
            _send(protocol.build_done(msg["request_id"]))
            return
