#!/usr/bin/env python3
"""Dependency-free protocol smoke check for the unoSDK starters.

Drives an agent subprocess through the complete protocol lifecycle --
initialize -> act (TURN / AFTER_DRAW / CHOOSE_INITIAL_COLOR) -> game_over --
plus a malformed-input line, a kill-and-respawn restart, and strict stdout
discipline. Standard library only; works with plain ``python3``.

The checks verify protocol-correctness for ANY valid strategy: replies must
echo the request id, return an action_id from the current request's legal
actions, and return a JSON checkpoint within the 1 MiB bound. They never
require a specific card choice, a keep-vs-play decision, or an unchanged
checkpoint -- a strategy that picks another legal card, keeps a drawn card,
or updates its memory passes.

Usage:
    python3 tools/check.py --agent python [--root DIR]
    python3 tools/check.py --agent ts [--root DIR]

Exit code is 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

PROTOCOL_VERSION = "1.0"


# ---------------------------------------------------------------------------
# fixtures: scripted organizer messages
# ---------------------------------------------------------------------------

def _hand(refs_kinds):
    out = []
    for i, (color, kind, value) in enumerate(refs_kinds):
        out.append({"card_ref": f"h{i}", "color": color, "kind": kind,
                    "value": value})
    return out


def _observation(phase, legal, seat=0, agent_extra=None):
    obs = {
        "seat": seat,
        "phase": phase,
        "turn_number": 7,
        "turns_completed": 6,
        "direction": 1,
        "active_color": "red",
        "hand": _hand([("red", "number", 3), ("blue", "number", 5),
                       (None, "wild", None)]),
        "hand_sizes": [3, 5, 4, 6],
        "top_discard": {"color": "red", "kind": "number", "value": 9},
        "draw_pile_size": 60,
        "discard_pile_size": 12,
        "history": [{"type": "game_start", "turn_number": 0, "seat": None,
                     "hand_sizes": [7, 7, 7, 7]}],
        "private_events": [],
        "drawn_card_ref": None,
        "legal_actions": legal,
        "finished_order": [],
        "is_finished": False,
    }
    if agent_extra:
        obs.update(agent_extra)
    return obs


def fixtures(game_id="smoke-1"):
    turn_legal = [
        {"action_id": "a0", "type": "play", "card_ref": "h0",
         "card": {"color": "red", "kind": "number", "value": 3}},
        {"action_id": "a1", "type": "play", "card_ref": "h2",
         "card": {"color": None, "kind": "wild", "value": None},
         "color": "blue"},
        {"action_id": "a2", "type": "draw"},
    ]
    return {
        "initialize": {
            "type": "initialize", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d0", "game_id": game_id, "seat": 0,
            "ruleset": "triad-uno-v1", "config": {"max_turns": 1000},
        },
        "turn": {
            "type": "act", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d1", "game_id": game_id,
            "observation": _observation("TURN", turn_legal),
            "agent_state": {"n": 1},
        },
        "turn_draw_only": {
            "type": "act", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d2", "game_id": game_id,
            "observation": _observation("TURN", [{"action_id": "a0",
                                                 "type": "draw"}]),
            "agent_state": None,
        },
        "after_draw": {
            "type": "act", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d3", "game_id": game_id,
            "observation": _observation(
                "AFTER_DRAW",
                [{"action_id": "a0", "type": "keep"},
                 {"action_id": "a1", "type": "play", "card_ref": "h1",
                  "card": {"color": "blue", "kind": "number", "value": 5}}],
                agent_extra={"drawn_card_ref": "h1"}),
            "agent_state": {"n": 2},
        },
        "choose_color": {
            "type": "act", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d4", "game_id": game_id,
            "observation": _observation(
                "CHOOSE_INITIAL_COLOR",
                [{"action_id": "a0", "type": "choose_color", "color": "red"},
                 {"action_id": "a1", "type": "choose_color", "color": "blue"}]),
            "agent_state": None,
        },
        "restart_turn": {
            "type": "act", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d5", "game_id": game_id,
            "observation": _observation("TURN", turn_legal),
            "agent_state": {"n": 2},
        },
        "game_over": {
            "type": "game_over", "protocol_version": PROTOCOL_VERSION,
            "request_id": f"{game_id}-d9", "game_id": game_id,
            "outcome": {"placements": [0, 1, 2, 3], "is_draw": False,
                        "unfinished": [], "reason": "all_placed"},
            "final_observation": _observation("FINISHED", []),
        },
    }


# ---------------------------------------------------------------------------
# session driver
# ---------------------------------------------------------------------------

class CheckFailure(Exception):
    pass


MAX_CHECKPOINT = 1024 * 1024  # 1 MiB serialized agent_state


def assert_legal_reply(reply, request):
    """Accept any protocol-correct answer to an act request.

    The action_id must come from THIS request's legal actions (any of them:
    another legal play, a keep, a colour choice are all fine), and the
    checkpoint must be JSON within the size bound (any value, including an
    updated memory -- echoing is not required).
    """
    legal_ids = {a["action_id"] for a in
                 request["observation"]["legal_actions"]}
    if reply.get("action_id") not in legal_ids:
        raise CheckFailure(f"illegal action {reply.get('action_id')!r}; "
                           f"legal: {sorted(legal_ids)}")
    state = reply.get("agent_state")
    if state is not None:
        try:
            size = len(json.dumps(state).encode("utf-8"))
        except (TypeError, ValueError):
            raise CheckFailure("checkpoint is not JSON-serializable")
        if size > MAX_CHECKPOINT:
            raise CheckFailure("checkpoint exceeds 1 MiB")
    return reply["action_id"]


class Session:
    """One agent process plus a background stdout reader."""

    def __init__(self, cmd, cwd):
        self.cmd = cmd
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1, cwd=cwd)
        self._queue: queue.Queue = queue.Queue()
        self._stderr = bytearray()
        self.stdout_lines: list[str] = []
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._drainer = threading.Thread(target=self._drain_stderr, daemon=True)
        self._reader.start()
        self._drainer.start()

    def _read_loop(self):
        try:
            try:
                for raw in self.proc.stdout:
                    self.stdout_lines.append(raw)
                    self._queue.put(raw)
            except (OSError, ValueError):
                pass  # pipes closed by kill(); remaining lines already queued
        finally:
            self._queue.put(None)

    def _drain_stderr(self):
        # Line iteration (not read(N)): each flushed log line must land in the
        # buffer promptly, while the process is still alive.
        try:
            for chunk in self.proc.stderr:
                self._stderr.extend(chunk.encode("utf-8", "replace"))
        except (OSError, ValueError):
            pass

    @property
    def stderr_text(self):
        return bytes(self._stderr).decode("utf-8", "replace")

    def send(self, msg):
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def send_raw(self, text):
        assert self.proc.stdin is not None
        self.proc.stdin.write(text)
        self.proc.stdin.flush()

    def recv(self, timeout=10.0):
        try:
            raw = self._queue.get(timeout=timeout)
        except queue.Empty:
            raise CheckFailure("timed out waiting for agent reply")
        if raw is None:
            raise CheckFailure("agent closed stdout without replying")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise CheckFailure(f"stdout is not protocol JSON: {raw.strip()[:120]}")

    def expect(self, mtype, request_id, timeout=10.0):
        msg = self.recv(timeout)
        if msg.get("type") != mtype:
            raise CheckFailure(f"expected {mtype}, got {msg}")
        if msg.get("request_id") != request_id:
            raise CheckFailure(f"request id not echoed: {msg}")
        return msg

    def expect_no_reply(self, timeout=1.0):
        try:
            raw = self._queue.get(timeout=timeout)
        except queue.Empty:
            return
        raise CheckFailure(f"agent replied to malformed input: {raw!r}"[:200])

    def kill(self):
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try:
                if stream is not None:
                    stream.close()
            except (OSError, ValueError):
                pass
        if self.proc.poll() is None:
            self.proc.kill()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

    def wait_exit(self, timeout=10.0):
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise CheckFailure("agent did not exit after game_over")


# ---------------------------------------------------------------------------
# the smoke lifecycle
# ---------------------------------------------------------------------------

def check_agent(cmd, cwd, label):
    """Run every check; return a list of (name, ok, detail)."""
    results: list[tuple[str, bool, str]] = []

    def record(name, func):
        try:
            detail = func() or ""
            results.append((name, True, detail))
        except CheckFailure as exc:
            results.append((name, False, str(exc)))
        except Exception as exc:  # noqa: BLE001 - report harness errors too
            results.append((name, False, f"harness error: {exc}"))

    fx = fixtures()
    held: dict = {}
    sessions: list[Session] = []

    def spawn():
        session = Session(cmd, cwd)
        sessions.append(session)
        held["s"] = session
        return session

    def t_initialize():
        spawn()
        held["s"].send(fx["initialize"])
        reply = held["s"].expect("ready", fx["initialize"]["request_id"])
        assert "agent_state" in reply, "ready must carry agent_state"
        return "ready echoes request id"

    def t_turn_answers_legally():
        held["s"].send(fx["turn"])
        reply = held["s"].expect("action", fx["turn"]["request_id"])
        aid = assert_legal_reply(reply, fx["turn"])
        return f"legal action {aid} with valid checkpoint"

    def t_malformed_input_ignored():
        held["s"].send_raw("this is not json\n")
        held["s"].expect_no_reply()
        if "ignoring non-JSON" not in held["s"].stderr_text:
            raise CheckFailure("malformed input was not logged to stderr")
        # The session must still be usable afterwards.
        held["s"].send(fx["turn_draw_only"])
        reply = held["s"].expect("action", fx["turn_draw_only"]["request_id"])
        aid = assert_legal_reply(reply, fx["turn_draw_only"])
        return f"no stdout reply; stderr logged; session survived ({aid})"

    def t_after_draw_answers_legally():
        held["s"].send(fx["after_draw"])
        reply = held["s"].expect("action", fx["after_draw"]["request_id"])
        aid = assert_legal_reply(reply, fx["after_draw"])
        return f"AFTER_DRAW answered legally ({aid})"

    def t_choose_color():
        held["s"].send(fx["choose_color"])
        reply = held["s"].expect("action", fx["choose_color"]["request_id"])
        aid = assert_legal_reply(reply, fx["choose_color"])
        return f"initial colour answered legally ({aid})"

    def t_restart_from_checkpoint():
        held["s"].kill()
        spawn()
        held["s"].send(fx["initialize"])
        held["s"].expect("ready", fx["initialize"]["request_id"])
        held["s"].send(fx["restart_turn"])
        reply = held["s"].expect("action", fx["restart_turn"]["request_id"])
        aid = assert_legal_reply(reply, fx["restart_turn"])
        return f"respawned agent answers from checkpoint alone ({aid})"

    def t_game_over():
        held["s"].send(fx["game_over"])
        held["s"].expect("done", fx["game_over"]["request_id"])
        held["s"].wait_exit()
        return "done acknowledged; process exited"

    def t_stdout_discipline():
        lines = [raw for session in sessions for raw in session.stdout_lines]
        for raw in lines:
            msg = json.loads(raw)
            assert msg.get("type") in ("ready", "action", "done"), msg
            assert isinstance(msg.get("request_id"), str), msg
        return f"{len(lines)} stdout lines, all protocol JSON"

    for name, func in [
        ("initialize", t_initialize),
        ("turn-answers-legally", t_turn_answers_legally),
        ("malformed-input", t_malformed_input_ignored),
        ("after-draw", t_after_draw_answers_legally),
        ("choose-color", t_choose_color),
        ("restart", t_restart_from_checkpoint),
        ("game-over", t_game_over),
        ("stdout-discipline", t_stdout_discipline),
    ]:
        record(name, func)
    if "s" in held:
        held["s"].kill()
    return results


def agent_command(kind, root, agent_path=None):
    if agent_path:
        path = Path(agent_path)
        if not path.is_absolute():
            path = Path(root) / path
        if kind == "ts":
            node = shutil.which("node")
            if node is None:
                raise CheckFailure("node not installed")
            return [node, str(path)]
        return [sys.executable, str(path)]
    if kind == "python":
        return [sys.executable, str(Path(root) / "src" / "agent.py")]
    if kind == "ts":
        node = shutil.which("node")
        if node is None:
            raise CheckFailure("node not installed")
        # Swapped layouts keep only src/agent.ts; otherwise use the template.
        swapped = Path(root) / "src" / "agent.ts"
        if swapped.exists():
            return [node, str(swapped)]
        return [node, str(Path(root) / "templates" / "typescript" / "src" / "agent.ts")]
    raise CheckFailure(f"unknown agent kind {kind!r}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="unoSDK protocol smoke check")
    ap.add_argument("--agent", choices=["python", "ts"], default="python")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--cwd", default=None)
    ap.add_argument("--agent-path", default=None,
                    help="agent script path relative to --root "
                         "(default: src/agent.py, or the JS template)")
    args = ap.parse_args(argv)
    try:
        cmd = agent_command(args.agent, args.root, args.agent_path)
    except CheckFailure as exc:
        print(f"SMOKE SKIP ({args.agent}): {exc}")
        return 2
    results = check_agent(cmd, args.cwd or args.root, args.agent)
    failed = 0
    for name, ok, detail in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        failed += 0 if ok else 1
    if failed:
        print(f"SMOKE FAILED ({args.agent}): {failed} failing checks")
        return 1
    print(f"SMOKE PASSED ({args.agent}): {len(results)} checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
