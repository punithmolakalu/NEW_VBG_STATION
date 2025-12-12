@echo off
REM Build script for VBG Stability Test executable
REM Run this script to build the executable

echo ========================================
echo Building VBG Stability Test Executable
echo ========================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Check if PyInstaller is installed
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
)

REM Check if Pillow is installed (for icon creation)
python -c "import PIL" >nul 2>&1
if errorlevel 1 (
    echo Pillow not found. Installing...
    pip install Pillow
)

REM Create icon if it doesn't exist
if not exist icon.ico (
    echo Creating icon...
    python create_icon.py
)

REM Build executable
echo.
echo Building executable...
python build_exe.py

if errorlevel 1 (
    echo.
    echo Build failed!
    pause
    exit /b 1
)

echo.
echo ========================================
echo Build Complete!
echo ========================================
echo.
echo Executable location: dist\VBGStabilityTest.exe
echo.
pause

