#!/usr/bin/env python3
"""unoSDK Python starter entrypoint (standard library only).

Usage:
    python src/agent.py          # speaks newline-JSON on stdin/stdout

Edit ``strategy.py`` to change how moves are picked. Do not print to stdout;
the adapter owns it. Diagnostics go to stderr.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from strategy import select_action  # noqa: E402
from uno_agent.adapter import run_agent  # noqa: E402


if __name__ == "__main__":
    run_agent(select_action)
