"""Protocol lifecycle tests for the Python starter (standard library only).

Runs the complete scripted lifecycle against ``src/agent.py`` with plain
``python3 -m unittest``: handshake, play preference, legal-action discipline,
checkpoint round-trip, malformed-input stdout discipline, restart from a
checkpoint, and terminal acknowledgement.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check  # noqa: E402

PY_AGENT = ROOT / "src" / "agent.py"
HAS_PY_AGENT = PY_AGENT.exists()


@unittest.skipUnless(HAS_PY_AGENT, "Python starter not present (swapped layout?)")
class PythonAgentTest(unittest.TestCase):
    def test_full_protocol_lifecycle(self):
        cmd = [sys.executable, str(PY_AGENT)]
        results = check.check_agent(cmd, str(ROOT), "python")
        failures = [f"{name}: {detail}" for name, ok, detail in results if not ok]
        self.assertEqual(failures, [], f"smoke failures: {failures}")
        self.assertGreaterEqual(len(results), 8)


def _obs(legal):
    return {"legal_actions": legal}


@unittest.skipUnless(HAS_PY_AGENT, "Python starter not present (swapped layout?)")
class DefaultStrategyTest(unittest.TestCase):
    """The default select_action prefers a play, else the first legal action."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "src"))
        from strategy import select_action
        cls.select_action = staticmethod(select_action)

    def test_prefers_first_play(self):
        legal = [{"action_id": "a0", "type": "draw"},
                 {"action_id": "a1", "type": "play"},
                 {"action_id": "a2", "type": "play"}]
        aid, state = self.select_action(_obs(legal), {"n": 1})
        self.assertEqual(aid, "a1")
        self.assertEqual(state, {"n": 1})

    def test_falls_back_to_first_legal_action(self):
        legal = [{"action_id": "a0", "type": "draw"}]
        aid, state = self.select_action(_obs(legal), None)
        self.assertEqual(aid, "a0")
        self.assertIsNone(state)


if __name__ == "__main__":
    unittest.main()
