#!/bin/sh
set -e

# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Source the environment
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

# Change to the repo directory
cd /home/admin/cc_pro/L1/workspace/zy10833/runs/qwen/repo

# Install dependencies
uv sync --all-extras

# Run the tests
uv run pytest src/app/tests/models/test_season.py -v --tb=short
