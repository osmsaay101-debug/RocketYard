@echo off
chcp 65001 >nul
echo ==========================================================
echo   ROCKET YARD - OTOMATIK GIT PULL + CO-OP DLL SENKRONU
echo ==========================================================
echo.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJ_DIR=%%~fI"
cd /d "%PROJ_DIR%"

tasklist /FI "IMAGENAME eq UnrealEditor.exe" 2>nul | find /I "UnrealEditor.exe" >nul
if not errorlevel 1 (
    echo [UYARI] UnrealEditor.exe acik! DLL guncellenebilmesi icin lutfen once UE5'i kapatin.
    pause
    exit /b 1
)

echo [1/3] Eski LiveCoding patch ve cakisan lokal DLL temizleniyor...
del /Q "%PROJ_DIR%\Binaries\Win64\*.patch_*" >nul 2>&1
git ls-files --error-unmatch Binaries/Win64/UnrealEditor-RocketYard.dll >nul 2>&1
if errorlevel 1 (
    del /Q "%PROJ_DIR%\Binaries\Win64\UnrealEditor-RocketYard.dll" >nul 2>&1
    del /Q "%PROJ_DIR%\Binaries\Win64\UnrealEditor.modules" >nul 2>&1
)

echo [2/3] git pull origin main calistiriliyor...
git pull origin main
if errorlevel 1 (
    echo [HATA] git pull basarisiz oldu! Yukaridaki mesaji kontrol edin.
    pause
    exit /b 1
)

echo [3/3] git lfs pull ile senkronize DLL indiriliyor...
git lfs pull

echo.
echo [OK] Her sey guncel! Simdi Tools\play_steam_coop.bat ile oyuna girebilirsin.
pause
