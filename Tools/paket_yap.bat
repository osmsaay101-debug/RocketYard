@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
echo ==========================================================
echo   ROCKET YARD - ARKADAS PAKETI (Development, Win64)
echo ==========================================================
echo Cikti: Build\Paket\RocketYard_Paket.zip  (Unreal gerekmeden calisir)
echo.
for %%I in ("%~dp0..") do set "PROJ_DIR=%%~fI"

set "UE_DIR="
for /f "tokens=2*" %%A in ('reg query "HKLM\SOFTWARE\EpicGames\Unreal Engine\5.8" /v "InstalledDirectory" 2^>nul') do (
    if exist "%%B\Engine\Build\BatchFiles\RunUAT.bat" set "UE_DIR=%%B"
)
if not defined UE_DIR for %%P in (
    "%USERPROFILE%\Epic Games\UE_5.8"
    "C:\Program Files\Epic Games\UE_5.8"
    "D:\Epic Games\UE_5.8"
    "D:\Program Files\Epic Games\UE_5.8"
    "E:\Epic Games\UE_5.8"
) do if not defined UE_DIR if exist "%%~P\Engine\Build\BatchFiles\RunUAT.bat" set "UE_DIR=%%~P"
if not defined UE_DIR (
    echo [HATA] Unreal Engine 5.8 bulunamadi.
    exit /b 1
)

call "%UE_DIR%\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="%PROJ_DIR%\RocketYard.uproject" -noP4 -utf8output -platform=Win64 -clientconfig=Development -build -nocompileeditor -cook -stage -pak -iostore -compressed -prereqs -nodebuginfo -archive -archivedirectory="%PROJ_DIR%\Build\Paket" -ubtargs="-NoHotReloadFromIDE"
if errorlevel 1 (
    echo [HATA] Paket cikmadi. Yukaridaki ilk "Error" satirina bakin.
    exit /b 1
)
set "OUT=%PROJ_DIR%\Build\Paket"
copy /Y "%PROJ_DIR%\Tools\paket_OKU.txt" "%OUT%\Windows\OKU.txt" >nul
if exist "%OUT%\RocketYard_Paket.zip" del /Q "%OUT%\RocketYard_Paket.zip"
"%SystemRoot%\System32\tar.exe" -a -c -f "%OUT%\RocketYard_Paket.zip" -C "%OUT%\Windows" --exclude "RocketYard/Saved" Engine RocketYard RocketYard.exe NOTICES.txt OKU.txt
if errorlevel 1 (
    echo [HATA] Zip yapilamadi. Klasor hazir: %OUT%\Windows
    exit /b 1
)
echo [OK] Arkadaslara gonderilecek dosya: %OUT%\RocketYard_Paket.zip
exit /b 0
