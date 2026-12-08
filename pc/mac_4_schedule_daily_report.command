#!/bin/bash
# WorkLog AI - build the daily report every night at 23:30 on this Mac.
# Use this on ONE machine only (the one that builds reports for all devices).
cd "$(dirname "$0")"
DIR="$(pwd)"
read -s -p "Paste your Anthropic API key and press Enter: " KEY; echo
printf "%s" "$KEY" > "$HOME/.worklog_api_key"; chmod 600 "$HOME/.worklog_api_key"
PLIST="$HOME/Library/LaunchAgents/com.worklog.dailyreport.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.worklog.dailyreport</string>
  <key>ProgramArguments</key>
  <array><string>$DIR/venv/bin/python</string><string>$DIR/reporter.py</string></array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>23</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>$DIR/report_log.txt</string>
  <key>StandardErrorPath</key><string>$DIR/report_log.txt</string>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null; launchctl load "$PLIST"
echo "Scheduled: daily report every night at 23:30 (if the Mac is asleep, it runs when it wakes)."
read -n1 -p "Press any key to close..."
