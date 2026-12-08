#!/bin/bash
# WorkLog AI - install on Mac (double-click this file)
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  echo "Python 3 not found. Install it from https://www.python.org/downloads/macos/ and run this again."
  read -n1 -p "Press any key..."; exit 1
fi
python3 -m venv venv && ./venv/bin/pip install --upgrade pip && ./venv/bin/pip install -r requirements.txt
chmod +x *.command *.sh 2>/dev/null
echo
echo "Done. Next: give Terminal permission in System Settings > Privacy & Security:"
echo "  - Accessibility      -> Terminal ON   (to read window text)"
echo "  - Input Monitoring   -> Terminal ON   (for the Ctrl+Option+M / P hotkeys)"
echo "  - Microphone         -> Terminal ON   (asked automatically on first start)"
echo "Then double-click mac_2_start_recorder.command"
read -n1 -p "Press any key to close..."
