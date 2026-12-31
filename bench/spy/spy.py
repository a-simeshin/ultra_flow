"""Spy hook: appends every hook input to $UF_SPY_LOG."""

import os
import sys
from pathlib import Path

log = os.environ.get("UF_SPY_LOG")
if log:
    with Path(log).open("a", encoding="utf-8") as f:
        f.write(sys.stdin.read().replace("\n", " ") + "\n")
