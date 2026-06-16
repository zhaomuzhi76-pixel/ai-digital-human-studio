#!/bin/bash
# Modified start.sh - 跳过依赖安装，直接启动

echo "========================================================================="
echo ""
echo "  ABUS Launcher [Version 3.0] - Quick Start Mode"
echo "  contact: abus.aikorea@gmail.com"
echo ""
echo "========================================================================="
echo ""

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Setup paths
INSTALL_DIR="$SCRIPT_DIR/installer_files"
CONDA_ROOT_PREFIX="$INSTALL_DIR/conda"
INSTALL_ENV_DIR="$INSTALL_DIR/env"

# Check if environment exists
if [ ! -d "$INSTALL_ENV_DIR" ]; then
    echo "ERROR: Environment not found at $INSTALL_ENV_DIR"
    echo "Please run original start.sh first to setup the environment"
    exit 1
fi

# Activate conda environment
CONDA_SH_PATH="$CONDA_ROOT_PREFIX/etc/profile.d/conda.sh"
if [ ! -f "$CONDA_SH_PATH" ]; then
    echo "ERROR: Conda not found at $CONDA_SH_PATH"
    exit 1
fi

source "$CONDA_SH_PATH"
conda activate "$INSTALL_ENV_DIR"

# Environment isolation
export PYTHONNOUSERSITE=1
export PYTHONPATH=
export PYTHONHOME=
export CUDA_PATH="$INSTALL_ENV_DIR"
export CUDA_HOME="$CUDA_PATH"
export LOG_LEVEL=DEBUG

# Skip installation and directly start
echo "Starting Voice-Pro..."
python start-voice.py
