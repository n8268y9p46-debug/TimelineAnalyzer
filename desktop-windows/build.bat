@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not defined TIMELINE_CMAKE set "TIMELINE_CMAKE=cmake"
if not defined TIMELINE_PYTHON set "TIMELINE_PYTHON=python"

echo [1/3] Building QuickJS-ng for Windows x64...
"%TIMELINE_CMAKE%" -S native -B build/native -G "Visual Studio 17 2022" -A x64 || exit /b 1
"%TIMELINE_CMAKE%" --build build/native --config Release || exit /b 1

echo [2/3] Checking PyInstaller...
"%TIMELINE_PYTHON%" -m PyInstaller --version >nul 2>nul
if errorlevel 1 "%TIMELINE_PYTHON%" -m pip install pyinstaller || exit /b 1

echo [3/3] Building single-file EXE...
"%TIMELINE_PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed --name TimelineAnalyzer --icon "%~dp0assets\icon.ico" --version-file "%~dp0version_info_timeline.txt" --add-data "%~dp0assets;assets" --add-binary "%~dp0build\native\Release\timeline_js.dll;." app_fast.py || exit /b 1

echo.
echo Done: dist\TimelineAnalyzer.exe
