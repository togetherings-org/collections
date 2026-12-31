#!/usr/bin/env bash
# Every test. Needs curl, nginx, and Playwright's Chromium.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for test in tests/test_index.py tests/box.py tests/browser.py; do
    echo "== $test"
    python3 "$test"
done
