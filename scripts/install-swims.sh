#!/bin/bash
# Swims Agent Installer
# Usage: curl -sSL <url>/install-swims.sh | bash
#    or: bash install-swims.sh [wheel_path]
#
# This script installs the swims agent using uv for Python management.
# It handles Python 3.13 installation and creates system-wide symlinks.

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info() { echo -e "${GREEN}[INFO]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

# Configuration
SWIMS_DIR="${HOME}/.local/swims"
SWIMS_BIN="${HOME}/.local/bin"
WHEEL_PATH="${1:-}"

info "Swims Agent Installer"
echo "================================"

# Step 1: Check/Install uv
if ! command -v uv &> /dev/null; then
    info "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${HOME}/.local/bin:${PATH}"
fi

UV_VERSION=$(uv --version 2>/dev/null || echo "not found")
info "uv version: ${UV_VERSION}"

# Step 2: Create swims directory
info "Creating swims directory at ${SWIMS_DIR}..."
mkdir -p "${SWIMS_DIR}"
mkdir -p "${SWIMS_BIN}"

# Step 3: Create venv with Python 3.13
info "Creating virtual environment with Python 3.13..."
cd "${SWIMS_DIR}"

if [ -d ".venv" ]; then
    warn "Existing venv found, removing..."
    rm -rf .venv
fi

uv venv --python 3.13

# Step 4: Install swims
info "Installing swims..."
if [ -n "${WHEEL_PATH}" ] && [ -f "${WHEEL_PATH}" ]; then
    info "Installing from wheel: ${WHEEL_PATH}"
    uv pip install "${WHEEL_PATH}[server]"
elif [ -f "/tmp/beheswim-latest.whl" ]; then
    info "Installing from /tmp/beheswim-latest.whl"
    uv pip install "/tmp/beheswim-latest.whl[server]"
else
    error "No wheel file found. Please provide wheel path or place it at /tmp/beheswim-latest.whl"
fi

# Step 5: Create symlinks
info "Creating symlinks..."
ln -sf "${SWIMS_DIR}/.venv/bin/swims" "${SWIMS_BIN}/swims"

# Step 6: Add to PATH in bashrc if not present
if ! grep -q '/.local/bin' "${HOME}/.bashrc" 2>/dev/null; then
    info "Adding ~/.local/bin to PATH in ~/.bashrc..."
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "${HOME}/.bashrc"
fi

# Step 7: Create system-wide symlink (requires sudo)
if [ -w /usr/local/bin ] || sudo -n true 2>/dev/null; then
    info "Creating system-wide symlink..."
    sudo ln -sf "${SWIMS_BIN}/swims" /usr/local/bin/swims 2>/dev/null || \
        warn "Could not create system-wide symlink (sudo required)"
else
    warn "Skipping system-wide symlink (no sudo access)"
    warn "Run manually: sudo ln -sf ${SWIMS_BIN}/swims /usr/local/bin/swims"
fi

# Step 8: Verify installation
info "Verifying installation..."
SWIMS_VERSION=$("${SWIMS_BIN}/swims" --version 2>/dev/null || echo "failed")

if [[ "${SWIMS_VERSION}" == *"swims"* ]]; then
    echo ""
    echo -e "${GREEN}================================${NC}"
    echo -e "${GREEN}Installation successful!${NC}"
    echo -e "${GREEN}================================${NC}"
    echo ""
    echo "Installed: ${SWIMS_VERSION}"
    echo "Location:  ${SWIMS_DIR}"
    echo ""
    echo "Commands:"
    echo "  swims start    - Start the agent daemon"
    echo "  swims stop     - Stop the agent daemon"
    echo "  swims status   - Show agent status"
    echo ""
    echo "To start now:"
    echo "  ${SWIMS_BIN}/swims start"
    echo ""
else
    error "Installation verification failed: ${SWIMS_VERSION}"
fi
