# sheet.ps1 out.jpg a b c ... : puts pictures of Saved/Play/<name> together in two columns
param([string]$Dir, [string]$Out, [string]$Names)
Add-Type -AssemblyName System.Drawing
$n = $Names -split ','; $w = 960; $h = 540; $rows = [math]::Ceiling($n.Count / 2)
$b = New-Object System.Drawing.Bitmap ($w * 2), ($h * $rows); $g = [System.Drawing.Graphics]::FromImage($b); $g.InterpolationMode = 'HighQualityBicubic'
for ($i = 0; $i -lt $n.Count; $i++) { $m = [System.Drawing.Image]::FromFile("$Dir\$($n[$i]).png"); $g.DrawImage($m, ($i % 2) * $w, [math]::Floor($i / 2) * $h, $w, $h); $m.Dispose() }
$c = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$p = New-Object System.Drawing.Imaging.EncoderParameters 1; $p.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 88L
$b.Save("$Dir\$Out.jpg", $c, $p)
