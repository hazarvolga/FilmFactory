@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
cd /d "%ROOT%"
set "FILMFACTORY_ROOT=%ROOT%"

echo ====================================================
echo   FilmFactory Studio - Kurulum ve Baslatma (Windows)
echo ====================================================

set "VENV_DIR=%ROOT%\vendor\videoturko\.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_PY%" (
  echo [1/4] Python sanal ortami olusturuluyor...
  if not exist "%ROOT%\vendor\videoturko" mkdir "%ROOT%\vendor\videoturko"
  where py >nul 2>&1
  if %errorlevel%==0 (
    py -3 -m venv "%VENV_DIR%"
  ) else (
    python -m venv "%VENV_DIR%"
  )
  if not exist "%VENV_PY%" (
    echo HATA: Python 3 bulunamadi. Once https://www.python.org/downloads/ kurun ^(Add Python to PATH isaretli^).
    pause
    exit /b 1
  )
)

"%VENV_PY%" -c "import fastapi, uvicorn, httpx, mcp" >nul 2>&1
if errorlevel 1 (
  echo [2/4] Gerekli Python kutuphaneleri kuruluyor...
  "%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
  "%VENV_PY%" -m pip install fastapi uvicorn httpx pydantic "mcp>=1.6.0" pillow numpy
) else (
  echo [2/4] Python kutuphaneleri hazir.
)

if not exist "%ROOT%\gui\frontend\dist\index.html" (
  where npm >nul 2>&1
  if %errorlevel%==0 (
    echo [3/4] Arayuz ^(React/Vite^) ilk kez derleniyor...
    pushd "%ROOT%\gui\frontend"
    call npm install
    call npm run build
    popd
  ) else (
    echo UYARI: Node.js ^(npm^) bulunamadi. https://nodejs.org adresinden Node.js kurup tekrar calistirin.
  )
) else (
  echo [3/4] Arayuz hazir.
)

echo [4/4] FilmFactory Studio baslatiliyor: http://127.0.0.1:8742
echo       ^(Bu pencere acik kaldigi surece uygulama calisir; kapatmak icin Ctrl+C^)
start "" "http://127.0.0.1:8742"
"%VENV_PY%" -m uvicorn gui.backend.app:app --host 127.0.0.1 --port 8742
pause
