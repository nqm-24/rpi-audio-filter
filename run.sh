#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MINIFORGE_DIR="$HOME/miniforge3"
ENV_NAME="audio_filter"

if [ ! -f "$MINIFORGE_DIR/etc/profile.d/conda.sh" ]; then
    echo "Error: Miniforge3 not found."
    echo "Please run setup first:"
    echo "bash setup.sh"
    exit 1
fi

source "$MINIFORGE_DIR/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"

export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"

cd "$PROJECT_DIR"

echo "Running audio_filter_alarm.py..."
echo "DISPLAY=$DISPLAY"
python audio_filter_alarm.py
