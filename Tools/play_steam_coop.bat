@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul

echo ==========================================================
echo   ROCKET YARD - STEAM CO-OP TEST BASLATICI (AppID 480)
echo ==========================================================
echo.

:: 1. Steam acik mi kontrol et
tasklist /FI "IMAGENAME eq steam.exe" 2>nul | find /I "steam.exe" >nul
if errorlevel 1 (
    echo [UYARI] Steam acik gorunmuyor! Lutfen once Steam uygulamasini acin.
    echo         Steam acilinca herhangi bir tusa basin...
    pause >nul
)

:: 2. Proje yolunu bul
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJ_DIR=%%~fI"
set "UPROJECT=%PROJ_DIR%\RocketYard.uproject"

if not exist "%UPROJECT%" (
    echo [HATA] RocketYard.uproject bulunamadi: %UPROJECT%
    pause
    exit /b 1
)

:: 3. UE 5.8 UnrealEditor.exe yolunu otomatik bul (Registry + standart klasorler)
set "UE_EXE="
for /f "tokens=2*" %%A in ('reg query "HKLM\SOFTWARE\EpicGames\Unreal Engine\5.8" /v "InstalledDirectory" 2^>nul') do (
    if exist "%%B\Engine\Binaries\Win64\UnrealEditor.exe" set "UE_EXE=%%B\Engine\Binaries\Win64\UnrealEditor.exe"
)

if not defined UE_EXE (
    for %%P in (
        "%USERPROFILE%\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
        "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
        "D:\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
        "D:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
        "E:\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
    ) do (
        if not defined UE_EXE if exist %%~P set "UE_EXE=%%~P"
    )
)

if not defined UE_EXE (
    echo [HATA] Unreal Engine 5.8 bulunamadi!
    echo Lutfen bu dosyayi not defteri ile acip UE_EXE yolunu kendi UE_5.8 klasorunuze gore yazin.
    pause
    exit /b 1
)

echo [OK] Proje : %UPROJECT%
echo [OK] Motor : %UE_EXE%
echo.

:: 4. Eski LiveCoding patch DLL kalintisi varsa temizle (NetChecksumMismatch onler)
if exist "%PROJ_DIR%\Binaries\Win64\*.patch_*" (
    del /Q "%PROJ_DIR%\Binaries\Win64\*.patch_*" >nul 2>&1
    echo [OK] Eski LiveCoding patch dosyalari temizlendi.
)

if not exist "%PROJ_DIR%\Binaries\Win64\UnrealEditor-RocketYard.dll" (
    echo [HATA] Binaries\Win64\UnrealEditor-RocketYard.dll bulunamadi!
    echo        Lutfen proje klasorunde "git pull origin main" yapin.
    pause
    exit /b 1
)
echo [OK] Senkronize C++ DLL hazir (UnrealEditor-RocketYard.dll)
echo.
echo [INFO] Oyun Steam Lobi (Map_MainMenu) ekraninda Standalone olarak baslatiliyor...
echo        - 1. Kisi (Host): Oda Kur / Host deyin, sonra Shift+Tab ile arkadaslari davet edin.
echo        - 2. ve 3. Kisi : Steam davetini kabul edin veya "Oyuna Katil" deyin.
echo.

start "" "%UE_EXE%" "%UPROJECT%" /Game/Maps/TestMaps/Map_MainMenu -game -windowed -ResX=1600 -ResY=900 -log

exit /b 0
