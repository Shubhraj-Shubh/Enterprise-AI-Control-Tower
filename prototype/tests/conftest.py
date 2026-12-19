"""Puts the prototype folder on sys.path so the tests import the same modules the demo does,
whether pytest is run from inside prototype/ or from the repo root.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
