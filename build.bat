@echo off
echo.
echo  ========================================
echo    NOVA  -  Building Executable
echo  ========================================
echo.

echo  [1/2] Installing PyInstaller...
pip install pyinstaller >nul 2>&1
echo        Done.
echo.

echo  [2/2] Building NOVA.exe ...
pyinstaller ^
  --onefile ^
  --windowed ^
  --name "NOVA" ^
  --hidden-import "pyttsx3.drivers" ^
  --hidden-import "pyttsx3.drivers.sapi5" ^
  --hidden-import "sounddevice" ^
  --hidden-import "speech_recognition" ^
  --hidden-import "duckduckgo_search" ^
  --hidden-import "bs4" ^
  --hidden-import "httpx" ^
  --hidden-import "anthropic" ^
  --hidden-import "edge_tts" ^
  --hidden-import "playsound" ^
  nova_gui.py

echo.
if exist dist\NOVA.exe (
    echo  ========================================
    echo   SUCCESS!  NOVA.exe is ready.
    echo.
    echo   Location:  dist\NOVA.exe
    echo.
    echo   IMPORTANT: Copy your .env file into
    echo   the same folder as NOVA.exe before
    echo   double-clicking it.
    echo  ========================================
) else (
    echo  Build may have failed. Check output above.
)
echo.
pause
