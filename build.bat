@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

:: ── اگر با دبل‌کلیک اجرا شد، یک پنجره ثابت باز کن که خودش بسته نشه ──
if /i "%~1" NEQ "_hold" (
    cmd /k "%~f0" _hold
    exit /b
)

echo ================================================================
echo  SmartIPTV - CUDA EXE Builder
echo ================================================================
echo.

:: ────────────────────────────────────────────────────────────────
echo [1/6] Checking CUDA packages...

python -c "import requests; print('  requests: OK')" 2>nul
if errorlevel 1 pip install requests
if errorlevel 1 goto :dep_error

python -c "import nvidia.cublas; print('  cublas: OK')" 2>nul
if errorlevel 1 pip install nvidia-cublas-cu12
if errorlevel 1 goto :dep_error

python -c "import nvidia.cudnn; print('  cudnn: OK')" 2>nul
if errorlevel 1 pip install nvidia-cudnn-cu12
if errorlevel 1 goto :dep_error

python -c "import nvidia.cuda_runtime; print('  cuda_runtime: OK')" 2>nul
if errorlevel 1 pip install nvidia-cuda-runtime-cu12
if errorlevel 1 goto :dep_error

python -c "import ctranslate2; print('  ctranslate2: OK')" 2>nul
if errorlevel 1 pip install ctranslate2
if errorlevel 1 goto :dep_error

python -c "import faster_whisper; print('  faster_whisper: OK')" 2>nul
if errorlevel 1 pip install faster-whisper
if errorlevel 1 goto :dep_error

echo.

:: ────────────────────────────────────────────────────────────────
echo [2/6] Checking core app packages...

python -c "import PyQt6.QtWebEngineWidgets; print('  PyQt6-WebEngine: OK')" 2>nul
if errorlevel 1 pip install PyQt6-WebEngine
if errorlevel 1 goto :dep_error

python -c "import vlc; print('  python-vlc: OK')" 2>nul
if errorlevel 1 pip install python-vlc
if errorlevel 1 goto :dep_error

python -c "import torch; print('  torch: OK')" 2>nul
if errorlevel 1 echo   WARNING: torch not installed - run "pip install torch" for GPU features

echo.

:: ────────────────────────────────────────────────────────────────
echo [3/6] Checking PyInstaller...

python -c "import PyInstaller; print('  PyInstaller: OK')" 2>nul
if errorlevel 1 pip install pyinstaller
if errorlevel 1 goto :dep_error

echo.

:: ────────────────────────────────────────────────────────────────
echo [4/6] Staging VLC runtime files...

if exist vlc_runtime\libvlc.dll goto :vlc_already_staged

set "VLC_DIR="
if exist "%ProgramFiles%\VideoLAN\VLC\libvlc.dll" set "VLC_DIR=%ProgramFiles%\VideoLAN\VLC"
if defined VLC_DIR goto :vlc_found

set "VLC_X86=%ProgramFiles(x86)%\VideoLAN\VLC"
if exist "!VLC_X86!\libvlc.dll" set "VLC_DIR=!VLC_X86!"
if defined VLC_DIR goto :vlc_found

echo   WARNING: VLC install not found under Program Files.
echo            Install 64-bit VLC from https://www.videolan.org/vlc/
echo            or manually copy libvlc.dll, libvlccore.dll and plugins\
echo            into vlc_runtime\ before building.
goto :vlc_done

:vlc_found
echo   Found VLC install at: !VLC_DIR!
if not exist vlc_runtime mkdir vlc_runtime
copy "!VLC_DIR!\libvlc.dll" vlc_runtime\ >nul
copy "!VLC_DIR!\libvlccore.dll" vlc_runtime\ >nul
xcopy "!VLC_DIR!\plugins" vlc_runtime\plugins\ /E /I /Y >nul
echo   VLC files staged into vlc_runtime\
goto :vlc_done

:vlc_already_staged
echo   vlc_runtime\libvlc.dll: already staged

:vlc_done
echo.

:: ────────────────────────────────────────────────────────────────
echo [5/6] Checking optional ad-block assets...

if exist sblock_ext echo   sblock_ext: OK
if not exist sblock_ext echo   sblock_ext not found - ad-block extension will be skipped

if exist sblock_domains.txt echo   sblock_domains.txt: OK
if not exist sblock_domains.txt echo   sblock_domains.txt not found - ad-block domain list will be skipped

echo.

:: ────────────────────────────────────────────────────────────────
echo [6/6] Checking icon file...

if exist icon.ico goto :icon_ok

set "ICON_FOUND=0"
for %%f in (*.ico) do (
    if "!ICON_FOUND!"=="0" (
        echo   Found %%f - copying to icon.ico
        copy "%%f" icon.ico >nul
        set "ICON_FOUND=1"
    )
)
if "!ICON_FOUND!"=="0" echo   WARNING: No .ico file found. Add icon.ico to this folder.
goto :icon_done

:icon_ok
echo   icon.ico: OK

:icon_done
echo.

:: ────────────────────────────────────────────────────────────────
echo Building EXE (this may take 5-10 minutes)...
echo.

pyinstaller SmartIPTV_cuda.spec --clean --noconfirm

if %ERRORLEVEL% == 0 goto :build_ok

echo.
echo ================================================================
echo  BUILD FAILED - check the log above
echo ================================================================
goto :end

:build_ok
echo.
echo ================================================================
echo  SUCCESS - EXE ready at: dist\SmartIPTV\SmartIPTV.exe
echo ================================================================
goto :end

:dep_error
echo.
echo ================================================================
echo  FAILED - Could not install a required package (see above)
echo  Make sure Python and pip are installed and in your PATH.
echo  Run: python --version  and  pip --version
echo ================================================================

:end
echo.
echo Press any key to close this window...
pause >nul
exit /b
