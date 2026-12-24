# G-129: puts the saved layout (layout.json) into the game: ground meshes and building made anew when needed, then map and table.
# The page starts it with "Oyuna uygula"; it can also be run by hand. What it does goes to Saved\DormEditor\status.txt and apply.log.
param([switch]$Dry)
$ErrorActionPreference = 'Stop'
$Root = Split-Path (Split-Path $PSScriptRoot)
$Out = Join-Path $Root 'Saved\DormEditor'
$Log = Join-Path $Out 'apply.log'
$Utf8 = New-Object Text.UTF8Encoding($false)
New-Item -ItemType Directory -Force $Out | Out-Null
function Set-Status([string]$Text) { [IO.File]::WriteAllText((Join-Path $Out 'status.txt'), $Text, $Utf8); Write-Host $Text }
function Stop-With([string]$Text) { Set-Status $Text; exit 1 }
function Invoke-Tool([string]$Exe, [string]$Arguments) {
    $p = Start-Process $Exe -ArgumentList $Arguments -WorkingDirectory $Root -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$Log.out" -RedirectStandardError "$Log.err"
    Get-Content "$Log.out", "$Log.err" | Add-Content $Log
    return $p.ExitCode
}
try {
    [IO.File]::WriteAllText($Log, '', $Utf8)
    $Project = Join-Path $Root 'RocketYard.uproject'
    $Open = Get-CimInstance Win32_Process -Filter "Name like 'UnrealEditor%'" | Where-Object { $_.CommandLine -and $_.CommandLine.Replace('/', '\') -like "*$Project*" }
    if ($Open) { Stop-With 'Uygulanmadı: oyun ya da Unreal açık. Kapatıp yeniden dene.' }

    # the engine this project uses
    $Version = (Get-Content $Project -Raw | ConvertFrom-Json).EngineAssociation
    $Dat = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
    $Places = @()
    if (Test-Path $Dat) { $Places += (Get-Content $Dat -Raw | ConvertFrom-Json).InstallationList | Where-Object { $_.AppName -eq "UE_$Version" } | ForEach-Object { $_.InstallLocation } }
    $Key = "HKLM:\SOFTWARE\EpicGames\Unreal Engine\$Version"
    if (Test-Path $Key) { $Places += (Get-ItemProperty $Key).InstalledDirectory }
    $Unreal = $Places | Where-Object { $_ } | ForEach-Object { Join-Path $_ 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $Unreal) { Stop-With "Uygulanmadı: Unreal $Version bulunamadı." }

    # lines, ground and the hole in the building are part of the models: made anew only when their numbers changed
    $Lay = Get-Content (Join-Path $PSScriptRoot 'layout.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $Built = Get-Content (Join-Path $PSScriptRoot 'built.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $Size = '{0}x{1} {2}x{3}' -f $Lay.football.w, $Lay.football.l, $Lay.basketball.w, $Lay.basketball.l
    $Import = @()
    $Jobs = @()
    if ($Built.pitches -ne $Size) { $Import += 'ground'; $Jobs += , @('Saha çizgileri yeni boyuta göre çiziliyor', 'Tools/Blender/build_dorm_fields_g27.py', 'fields') }
    if ($Built.dormHole -ne $Lay.dormHole.bricks) { $Import += 'cellblock'; $Jobs += , @('Koğuş duvarındaki delik taşınıyor', 'Tools/Blender/build_dorm_cellblock_g47.py', '') }
    if ($Jobs) {
        $Blender = Get-ChildItem "$env:ProgramFiles\Blender Foundation\*\blender.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
        if (-not $Blender) { Stop-With 'Uygulanmadı: saha boyutu ve koğuş deliği için Blender gerekiyor.' }
        foreach ($Job in $Jobs) {
            Set-Status $Job[0]
            $Code = Invoke-Tool $Blender.FullName ("--background --factory-startup --python-exit-code 1 --python {0} -- {1}" -f $Job[1], $Job[2])
            if ($Code) { Stop-With "Olmadı: $($Job[0]). Ayrıntı Saved\DormEditor\apply.log dosyasında." }
        }
    }
    Set-Status 'Haritaya yerleştiriliyor (birkaç dakika sürer)'
    $Do = if ($Dry) { 'dry' } else { 'apply' }
    if ($Import) { $Do += ' import=' + ($Import -join ',') }
    $Script = (Join-Path $Root 'Tools\UE5\dorm_layout_g129.py').Replace('\', '/')
    [void](Invoke-Tool $Unreal "`"$Project`" -run=pythonscript -script=`"$Script $Do`" -unattended -nosplash -nullrhi -stdout")
    $Said = Select-String -Path $Log -Pattern 'VV (map saved|map not saved.*)' | Select-Object -Last 1
    if (-not $Said) { Stop-With 'Olmadı: harita kaydedilmedi. Ayrıntı Saved\DormEditor\apply.log dosyasında.' }
    if (-not $Dry) { [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'built.json'), (@{ pitches = $Size; dormHole = $Lay.dormHole.bricks } | ConvertTo-Json -Compress) + "`n", $Utf8) }
    Set-Status 'Bitti. Oyunu açınca yeni yerleşimi görürsün.'
}
catch { Stop-With "Olmadı: $_" }
