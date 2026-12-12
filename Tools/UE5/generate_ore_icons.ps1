Add-Type -AssemblyName System.Drawing
$outDir = "C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\UI\Theme\ConceptC"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Make-Icon($name, $drawBlock) {
    $bmp = New-Object System.Drawing.Bitmap(128, 128)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)
    & $drawBlock $g
    $path = Join-Path $outDir $name
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output "[ICON_OK] $name"
}

# 1) T_Icon_IronOre.png (chunky grey-brown rock with rusty orange-metallic iron nuggets)
Make-Icon "T_Icon_IronOre.png" {
    param($g)
    $pts = [System.Drawing.PointF[]]@(
        (New-Object System.Drawing.PointF(24, 88)),
        (New-Object System.Drawing.PointF(20, 56)),
        (New-Object System.Drawing.PointF(42, 26)),
        (New-Object System.Drawing.PointF(82, 24)),
        (New-Object System.Drawing.PointF(106, 52)),
        (New-Object System.Drawing.PointF(100, 92)),
        (New-Object System.Drawing.PointF(62, 104))
    )
    $bRock = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 86, 82, 80))
    $pOut  = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 36, 34, 34), 5)
    $g.FillPolygon($bRock, $pts)
    $g.DrawPolygon($pOut, $pts)
    $bOre = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 212, 126, 56))
    $bHi  = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 245, 190, 120))
    $g.FillEllipse($bOre, 36, 42, 22, 18); $g.FillEllipse($bHi, 41, 45, 8, 6)
    $g.FillEllipse($bOre, 68, 36, 24, 20); $g.FillEllipse($bHi, 73, 40, 9, 6)
    $g.FillEllipse($bOre, 50, 68, 28, 20); $g.FillEllipse($bHi, 56, 72, 10, 6)
}

# 2) T_Icon_MetalSupport.png (riveted steel I-beam / metal brace bar)
Make-Icon "T_Icon_MetalSupport.png" {
    param($g)
    $g.TranslateTransform(64, 64)
    $g.RotateTransform(-38)
    $bSteel = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 130, 146, 158))
    $bDark  = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 74, 86, 94))
    $pOut   = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 30, 34, 38), 4)
    $g.FillRectangle($bSteel, -48, -14, 96, 28)
    $g.FillRectangle($bDark, -48, -4, 96, 8)
    $g.DrawRectangle($pOut, -48, -14, 96, 28)
    # End gusset flanges & rivets
    $bBolt = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 226, 184, 46))
    $g.FillEllipse($bBolt, -38, -4, 8, 8)
    $g.FillEllipse($bBolt, -16, -4, 8, 8)
    $g.FillEllipse($bBolt,  10, -4, 8, 8)
    $g.FillEllipse($bBolt,  32, -4, 8, 8)
}
