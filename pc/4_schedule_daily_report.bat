@echo off
REM Builds the daily report every night at 23:30. Run this on ONE machine only (e.g. office PC).
schtasks /Create /TN "WorkLog AI Daily Report" /TR "\"%~dp0run_report.bat\"" /SC DAILY /ST 23:30 /F
pause
