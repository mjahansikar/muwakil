@echo off
cd /d "%~dp0"
python reporter.py >> report_log.txt 2>&1
