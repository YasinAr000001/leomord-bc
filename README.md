# Blip Auto

This compact package includes the Playwright script and `mail_config.json`.

## Setup

Run this once in Ubuntu/Debian or Ubuntu under Termux:

```bash
bash setup.sh
```

It creates `venv-run`, installs Playwright, and downloads Chromium. Internet access is needed during setup.

## Run with a visible browser

```bash
./venv-run/bin/python blip_auto_playwright.py --code YOUR_CODE --target 1 --no-headless
```

Keep `mail_config.json` beside `blip_auto_playwright.py`.
