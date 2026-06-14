#!/bin/bash
set -e
cd /home/admin/cc_pro/L1/workspace/zy10820/runs/qwen/repo
export PYTHONPATH=src
export DJANGO_SETTINGS_MODULE=config.test_settings
python3 -m pytest src/app/tests/test_statistics.py -v
