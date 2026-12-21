"""Command-line interface for TIMES-NZ preparation."""

import argparse
import subprocess
import sys
from importlib.util import find_spec

from prepare_times_nz.utilities.filepaths import PREP_LOCATION


def main() -> int:
    """Build and serve a live preview of the model documentation."""
    parser = argparse.ArgumentParser(prog="prepare-times-nz")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build-local-docs", help="Build and serve the docs locally")
    parser.parse_args()

    if find_spec("sphinx_autobuild") is None:
        parser.error(
            "Install the documentation dependencies with 'uv sync --group docs'."
        )

    try:
        return subprocess.run(
            [sys.executable, "-m", "sphinx_autobuild", "-E", "source", "build/html"],
            cwd=PREP_LOCATION / "docs",
            check=False,
        ).returncode
    except KeyboardInterrupt:
        return 130
