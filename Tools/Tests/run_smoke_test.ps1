# Rocket Yard - runs the 2 player smoke test (Tools/Tests/smoke_test_2p.py) and prints the result.
# Usage (from the repo root):
#   powershell -ExecutionPolicy Bypass -File Tools\Tests\run_smoke_test.ps1
#   powershell -ExecutionPolicy Bypass -File Tools\Tests\run_smoke_test.ps1 -EngineDir "D:\Epic Games\UE_5.8" -ShowWindow
# Exit code: 0 = PASS, 1 = FAIL, 2 = could not run.

param(
    [string]$EngineDir = $env:UE_ROOT,
    [switch]$ShowWindow,
    [int]$TimeoutSeconds = 540
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$project = Join-Path $repo 'RocketYard.uproject'
$script = (Join-Path $PSScriptRoot 'smoke_test_2p.py') -replace '\\', '/'

# 1) Find the engine
$candidates = @()
if ($EngineDir) { $candidates += $EngineDir }
try { $candidates += (Get-ItemProperty -Path 'HKLM:\SOFTWARE\EpicGames\Unreal Engine\5.8' -ErrorAction Stop).InstalledDirectory } catch {}
$candidates += @(
    (Join-Path $env:ProgramFiles 'Epic Games\UE_5.8'),
    (Join-Path $env:USERPROFILE 'Epic Games\UE_5.8'),
    'D:\Epic Games\UE_5.8', 'E:\Epic Games\UE_5.8', 'D:\UE_5.8'
)
$editor = $null
foreach ($c in $candidates) {
    if (-not $c) { continue }
    $exe = Join-Path $c 'Engine\Binaries\Win64\UnrealEditor.exe'
    if (Test-Path $exe) { $editor = $exe; break }
}
if (-not $editor) {
    Write-Host 'UnrealEditor.exe bulunamadi. -EngineDir "<UE_5.8 klasoru>" ile ya da UE_ROOT ortam degiskeniyle verin.' -ForegroundColor Red
    exit 2
}
Write-Host "Motor : $editor"
Write-Host "Proje : $project"

# 2) Run the editor with the test script
$outRoot = Join-Path $repo 'Saved\SmokeTest'
$before = @()
if (Test-Path $outRoot) { $before = Get-ChildItem $outRoot -Directory | ForEach-Object { $_.Name } }

$editorArgs = @(
    "`"$project`"",
    "-ExecCmds=`"py $script`"",
    '-unattended', '-nosplash', '-nosound', '-nop4',
    # Fallback in case Python cannot set the PIE options: listen server, 2 players, one process.
    '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNetMode=PIE_ListenServer,[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNumberOfClients=2,[/Script/UnrealEd.LevelEditorPlaySettings]:RunUnderOneProcess=True'
)
if (-not $ShowWindow) { $editorArgs += '-RenderOffscreen' }

Write-Host 'Editor aciliyor; test 2-4 dakika surer...'
$p = Start-Process -FilePath $editor -ArgumentList $editorArgs -PassThru
if (-not $p.WaitForExit($TimeoutSeconds * 1000)) {
    Write-Host "Test $TimeoutSeconds sn icinde bitmedi; editor kapatiliyor." -ForegroundColor Red
    Stop-Process -Id $p.Id -Force
    exit 2
}

# 3) Print the result
$new = @()
if (Test-Path $outRoot) { $new = Get-ChildItem $outRoot -Directory | Where-Object { $before -notcontains $_.Name } | Sort-Object Name }
if (-not $new) {
    Write-Host 'Sonuc klasoru olusmadi. Saved\Logs\RocketYard.log dosyasinda "SMOKE" ve "LogPython: Error" satirlarina bakin.' -ForegroundColor Red
    exit 2
}
$dir = $new[-1].FullName
$log = Join-Path $dir 'smoke_log.txt'
if (Test-Path $log) { Get-Content $log -Encoding UTF8 }
$resultFile = Join-Path $dir 'result.json'
if (-not (Test-Path $resultFile)) { Write-Host 'result.json yok.' -ForegroundColor Red; exit 2 }
$result = Get-Content $resultFile -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Host ''
Write-Host "Klasor: $dir"
if ($result.result -eq 'PASS') {
    Write-Host 'SONUC: PASS' -ForegroundColor Green
    exit 0
}
Write-Host 'SONUC: FAIL' -ForegroundColor Red
exit 1
