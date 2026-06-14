#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="audio_filter"
MINIFORGE_DIR="$HOME/miniforge3"
MINIFORGE_INSTALLER="$PROJECT_DIR/third_party/Miniforge3-Linux-aarch64.sh"

echo "========================================"
echo "Raspberry Pi Audio Filter Setup"
echo "========================================"

echo "Checking system architecture..."
ARCH="$(uname -m)"
if [ "$ARCH" != "aarch64" ]; then
    echo "Error: this project requires Raspberry Pi 64-bit OS."
    echo "Required architecture: aarch64"
    echo "Current architecture: $ARCH"
    exit 1
fi

echo "Architecture OK: $ARCH"

echo "Installing system dependencies..."
sudo apt update
sudo apt install -y \
    git \
    wget \
    curl \
    bzip2 \
    build-essential \
    alsa-utils \
    portaudio19-dev \
    libportaudio2 \
    libportaudiocpp0

echo "Checking Miniforge3 installer..."
if [ ! -f "$MINIFORGE_INSTALLER" ]; then
    echo "Error: Miniforge3 installer not found."
    echo "Expected file:"
    echo "$MINIFORGE_INSTALLER"
    echo ""
    echo "Please put Miniforge3-Linux-aarch64.sh into:"
    echo "$PROJECT_DIR/third_party/"
    exit 1
fi

echo "Checking Miniforge3 installation..."
if [ ! -x "$MINIFORGE_DIR/bin/conda" ]; then
    echo "Miniforge3 not found. Installing from local installer..."
    bash "$MINIFORGE_INSTALLER" -b -p "$MINIFORGE_DIR"
else
    echo "Miniforge3 already installed."
fi

source "$MINIFORGE_DIR/etc/profile.d/conda.sh"

echo "Configuring conda..."
conda config --set auto_activate_base false

echo "Creating or updating conda environment: $ENV_NAME"
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
    echo "Environment already exists. Updating..."
    conda env update -n "$ENV_NAME" -f "$PROJECT_DIR/environment.yml" --prune
else
    echo "Creating new environment..."
    conda env create -f "$PROJECT_DIR/environment.yml"
fi

echo "Installing PyAudio..."
conda run -n "$ENV_NAME" python -m pip install --upgrade pip
conda run -n "$ENV_NAME" python -m pip install pyaudio

echo "Testing Python dependencies..."
conda run -n "$ENV_NAME" python - <<'PY'
import numpy
import scipy
import matplotlib
import tkinter
import pyaudio
print("All Python dependencies are OK.")
PY

echo "========================================"
echo "Setup finished successfully."
echo "Run the program with:"
echo "bash run.sh"
echo "========================================"
