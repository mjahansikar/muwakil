@echo off
cd /d "%~dp0"
echo Installing WorkLog AI...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
echo Done. Now set your API key once:  setx ANTHROPIC_API_KEY "sk-ant-..."
pause
