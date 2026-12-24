"""Every script reads paths relative to the project folder, so the tests run from there."""

import os
from pathlib import Path

os.chdir(Path(__file__).parents[1])
