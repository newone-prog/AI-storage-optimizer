"""
Ensures the project root is on sys.path so tests can import core/gui/utils.
"""

import sys
import os

# Add the project root (one level up from tests/) to sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
