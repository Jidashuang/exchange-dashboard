#!/bin/sh
# Offline verification, including the actual packaged CLI startup path.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
uv run --no-editable --extra dev exchange-probe --help >/dev/null
uv run --no-editable --extra dev exchange-probe --version
uv run --no-editable --extra dev ruff check .
uv run --no-editable --extra dev ruff format --check .
uv run --no-editable --extra dev pytest
