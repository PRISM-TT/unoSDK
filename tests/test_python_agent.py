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


class PythonAgentTest(unittest.TestCase):
    def test_full_protocol_lifecycle(self):
        cmd = [sys.executable, str(ROOT / "src" / "agent.py")]
        results = check.check_agent(cmd, str(ROOT), "python")
        failures = [f"{name}: {detail}" for name, ok, detail in results if not ok]
        self.assertEqual(failures, [], f"smoke failures: {failures}")
        self.assertGreaterEqual(len(results), 8)


if __name__ == "__main__":
    unittest.main()
