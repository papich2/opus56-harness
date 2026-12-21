#!/usr/bin/env bash
set -euo pipefail
TARGET="${1:-$(pwd)}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/cli/opus56.py" init "$TARGET"
python3 "$SCRIPT_DIR/cli/opus56.py" audit "$TARGET"
