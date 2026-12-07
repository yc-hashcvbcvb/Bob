@echo off
cd /d "%~dp0"
set "MODEL=qwen3:8b"
if /i "%~1"=="4b" set "MODEL=qwen3:4b"
where ollama >nul 2>nul || (echo Install and start Ollama first.& pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv || goto fail
)
if not exist ".venv\.bob_installed" (
  ".venv\Scripts\python.exe" -m pip install --upgrade pip || goto fail
  ".venv\Scripts\python.exe" -m pip install chatterbox-tts || goto fail
  echo installed>".venv\.bob_installed"
)
ollama pull %MODEL% || goto fail
".venv\Scripts\python.exe" server.py --model %MODEL%
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or startup failed. Read the error above.
pause
exit /b 1
