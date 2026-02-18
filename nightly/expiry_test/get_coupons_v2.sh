#!/bin/bash
# Helper script to run get_coupons_v2.py with the virtual environment

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PATH="$SCRIPT_DIR/../../.venv"

# Check if virtual environment exists
if [ ! -d "$VENV_PATH" ]; then
    echo "Error: Virtual environment not found at $VENV_PATH" >&2
    exit 1
fi

# Activate virtual environment and run script
source "$VENV_PATH/bin/activate"
python3 "$SCRIPT_DIR/get_coupons_v2.py" "$@"
deactivate

