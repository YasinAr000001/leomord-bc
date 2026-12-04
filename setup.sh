#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is missing. Follow the README to install it first." >&2
  exit 1
fi

if [[ ! -x venv-run/bin/python ]]; then
  python3 -m venv venv-run
fi

venv-run/bin/python -m pip install --upgrade pip
venv-run/bin/python -m pip install playwright
venv-run/bin/python -m playwright install chromium

if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  venv-run/bin/python -m playwright install-deps chromium
elif command -v sudo >/dev/null 2>&1; then
  sudo venv-run/bin/python -m playwright install-deps chromium
else
  echo "System browser dependencies need root. Run this setup inside Ubuntu/ Debian with sudo or as root." >&2
  exit 1
fi

echo "Setup complete. Run: ./venv-run/bin/python blip_auto_playwright.py --code YOUR_CODE --target 1 --no-headless"
