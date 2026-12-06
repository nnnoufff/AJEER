@echo off
rem Member 1: start the vision service with the real model (Windows).
rem Weights are not in git: put them in data\models first. Override with VISION_MODEL_PATH.
cd /d "%~dp0"
set MOCK=false
if "%VISION_MODEL_PATH%"=="" set "VISION_MODEL_PATH=%~dp0..\..\data\models\damage-yolov8s.pt"
if not exist "%VISION_MODEL_PATH%" (
  echo Model not found: %VISION_MODEL_PATH%
  echo Put the weights there or set VISION_MODEL_PATH. See README.md.
  pause
  exit /b 1
)
echo Vision service: real model %VISION_MODEL_PATH%
echo Check http://localhost:8001/health
uvicorn app.main:app --port 8001
pause
