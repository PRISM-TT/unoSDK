"""Protocol lifecycle tests for the JavaScript starter.

Runs the same scripted lifecycle as the Python starter against
``templates/javascript/src/agent.js``. Skips cleanly when Node is absent
(the JS runtime itself is required to execute the agent, not a dev tool).
"""

import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check  # noqa: E402

NODE = shutil.which("node")
JS_AGENT = ROOT / "templates" / "javascript" / "src" / "agent.js"


@unittest.skipIf(NODE is None, "node not installed")
class JsAgentTest(unittest.TestCase):
    def test_full_protocol_lifecycle(self):
        results = check.check_agent([NODE, str(JS_AGENT)], str(ROOT), "js")
        failures = [f"{name}: {detail}" for name, ok, detail in results if not ok]
        self.assertEqual(failures, [], f"smoke failures: {failures}")
        self.assertGreaterEqual(len(results), 8)


if __name__ == "__main__":
    unittest.main()
