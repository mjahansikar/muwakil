#!/bin/bash
# WorkLog AI - build today's report now (needs the API key, see mac_4_schedule_daily_report.command)
cd "$(dirname "$0")"
./venv/bin/python reporter.py "$@"
read -n1 -p "Press any key to close..."
