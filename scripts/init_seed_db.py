"""Initialize the bundled fixture catalogue without touching production."""

import argparse
from pathlib import Path

from seriesmate_mcp.db import init_seed

parser = argparse.ArgumentParser()
parser.add_argument("path", nargs="?", default="data/seed.db")
args = parser.parse_args()
path = Path(args.path).resolve()
init_seed(path)
print(path)
