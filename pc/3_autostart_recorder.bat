@echo off
REM Starts the recorder automatically every time you log in to Windows (run on PC AND laptop)
schtasks /Create /TN "WorkLog AI Recorder" /TR "\"%~dp02_start_recorder.bat\"" /SC ONLOGON /RL LIMITED /F
pause
