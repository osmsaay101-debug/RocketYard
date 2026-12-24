# G-129: serves the dorm island editor on this computer only (http://localhost:<Port>/). Needs nothing but Windows.
#   GET  /            the page, its pictures, base.json (what stands where, from the map), layout.json (what was saved)
#   POST /layout.json saves the layout
#   POST /apply       starts apply.ps1 (puts the saved layout into the map); GET /apply tells how far it is
param([int]$Port = 8129, [switch]$Open)
$ErrorActionPreference = 'Stop'
$Here = $PSScriptRoot
$Out = Join-Path (Split-Path (Split-Path $Here)) 'Saved\DormEditor'
$Status = Join-Path $Out 'status.txt'
$Self = "http://localhost:$Port"
$Types = @{ '.html' = 'text/html; charset=utf-8'; '.json' = 'application/json; charset=utf-8'; '.js' = 'text/javascript; charset=utf-8'; '.png' = 'image/png'; '.jpg' = 'image/jpeg' }
$Utf8 = New-Object Text.UTF8Encoding($false)
New-Item -ItemType Directory -Force $Out | Out-Null
$script:Job = $null

function Send-Bytes($Ctx, [int]$Code, [string]$Type, [byte[]]$Bytes) {
    $Ctx.Response.StatusCode = $Code
    $Ctx.Response.ContentType = $Type
    $Ctx.Response.Headers['Cache-Control'] = 'no-store'
    $Ctx.Response.ContentLength64 = $Bytes.Length
    $Ctx.Response.OutputStream.Write($Bytes, 0, $Bytes.Length)
}
function Send-Json($Ctx, [int]$Code, $Value) { Send-Bytes $Ctx $Code $Types['.json'] $Utf8.GetBytes((ConvertTo-Json $Value -Compress)) }

$Listener = New-Object Net.HttpListener
$Listener.Prefixes.Add("$Self/")
try { $Listener.Start() } catch {
    if ($Open) { Start-Process $Self; return }   # it runs already
    throw
}
Write-Host "Kogus adasi editoru: $Self  (kapatmak icin bu pencereyi kapat)"
if ($Open) { Start-Process $Self }
while ($Listener.IsListening) {
    $Ctx = $Listener.GetContext()
    try {
        $Path = [Uri]::UnescapeDataString($Ctx.Request.Url.AbsolutePath).TrimStart('/')
        if ($Ctx.Request.HttpMethod -eq 'POST') {
            # another web page must not be able to write here
            if ($Ctx.Request.Headers['Origin'] -ne $Self -or $Ctx.Request.ContentType -notlike 'application/json*') { Send-Json $Ctx 403 @{ error = 'origin' }; continue }
            if ($Path -eq 'layout.json' -and $Ctx.Request.ContentLength64 -lt 400000) {
                $Text = (New-Object IO.StreamReader($Ctx.Request.InputStream, $Utf8)).ReadToEnd()
                $Doc = $Text | ConvertFrom-Json
                if (-not $Doc.dorm -or -not $Doc.football -or -not $Doc.gym) { Send-Json $Ctx 400 @{ error = 'layout' }; continue }
                [IO.File]::WriteAllText((Join-Path $Here 'layout.json'), $Text.Trim() + "`n", $Utf8)
                Send-Json $Ctx 200 @{ ok = $true }
            }
            elseif ($Path -eq 'apply') {
                if ($script:Job -and -not $script:Job.HasExited) { Send-Json $Ctx 409 @{ error = 'running' }; continue }
                [IO.File]::WriteAllText($Status, 'Başlıyor', $Utf8)
                $script:Job = Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $Here 'apply.ps1')`"")
                Send-Json $Ctx 200 @{ ok = $true }
            }
            else { Send-Json $Ctx 404 @{ error = 'path' } }
            continue
        }
        if ($Path -eq 'apply') {
            $Line = if (Test-Path $Status) { [IO.File]::ReadAllText($Status, $Utf8) } else { '' }
            Send-Json $Ctx 200 @{ running = [bool]($script:Job -and -not $script:Job.HasExited); text = $Line }
            continue
        }
        if (-not $Path) { $Path = 'index.html' }
        $File = [IO.Path]::GetFullPath((Join-Path $Here $Path))
        $Type = $Types[[IO.Path]::GetExtension($File)]
        if ($Type -and $File.StartsWith($Here + '\') -and (Test-Path $File -PathType Leaf)) { Send-Bytes $Ctx 200 $Type ([IO.File]::ReadAllBytes($File)) }
        else { Send-Json $Ctx 404 @{ error = 'file' } }
    }
    catch { try { Send-Json $Ctx 500 @{ error = "$_" } } catch { } }
    finally { try { $Ctx.Response.Close() } catch { } }
}
