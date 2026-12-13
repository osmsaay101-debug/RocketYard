Add-Type -AssemblyName System.Drawing

$outDir = "C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\UI\Theme\ConceptC"
New-Item -ItemType Directory -Force $outDir | Out-Null

function New-Canvas([int]$w, [int]$h) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)
    return @($bmp, $g)
}

function Save-Png($bmp, $g, [string]$name) {
    $g.Dispose()
    $path = Join-Path $outDir "$name.png"
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Output "[ICON_OK] $name.png"
}

function Col([int]$a, [int]$r, [int]$g, [int]$b) { [System.Drawing.Color]::FromArgb($a, $r, $g, $b) }

function Fill-RoundRect($g, $brush, [float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90)
    $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    $g.FillPath($brush, $p)
    $p.Dispose()
}

function Draw-RoundRect($g, $pen, [float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90)
    $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    $g.DrawPath($pen, $p)
    $p.Dispose()
}

# 1) T_HUD_RingFrame (256x256 riveted rusty-iron circular bezel matching Concept C!)
$c = New-Canvas 256 256; $bmp = $c[0]; $g = $c[1]
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 58 46 39)), 14, 14, 228, 228)
$g.DrawEllipse((New-Object System.Drawing.Pen (Col 255 24 20 18), 6), 14, 14, 228, 228)
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 245 30 27 25)), 30, 30, 196, 196)
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 54 45 38)), 64, 64, 128, 128)
$g.DrawEllipse((New-Object System.Drawing.Pen (Col 255 24 20 18), 5), 64, 64, 128, 128)
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 240 42 36 32)), 76, 76, 104, 104)
# Vertical center divider between green (left) and yellow (right)
$g.FillRectangle((New-Object System.Drawing.SolidBrush (Col 255 28 24 22)), 124, 14, 8, 52)
$g.FillRectangle((New-Object System.Drawing.SolidBrush (Col 255 28 24 22)), 124, 190, 8, 52)
# 4 Rivet lugs at 45, 135, 225, 315 deg
foreach ($deg in @(45, 135, 225, 315)) {
    $rad = $deg * [Math]::PI / 180.0
    $rx = 128 + [Math]::Cos($rad) * 110 - 12
    $ry = 128 + [Math]::Sin($rad) * 110 - 12
    $g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 82 68 58)), $rx, $ry, 24, 24)
    $g.DrawEllipse((New-Object System.Drawing.Pen (Col 255 24 20 18), 3), $rx, $ry, 24, 24)
    $g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 128 112 96)), $rx + 6, $ry + 6, 8, 8)
}
# Mini Green Shield/Heart icon on left + Yellow Lightning Bolt (STAMINA!) on right
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 48 200 96)), 38, 118, 18, 18)
$boltPts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(211, 112)),
    (New-Object System.Drawing.PointF(201, 128)),
    (New-Object System.Drawing.PointF(209, 128)),
    (New-Object System.Drawing.PointF(203, 144)),
    (New-Object System.Drawing.PointF(217, 124)),
    (New-Object System.Drawing.PointF(209, 124))
)
$g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 255 248 212 48)), $boltPts)
Save-Png $bmp $g "T_HUD_RingFrame"

# 2) T_UI_SlotNormal (128x128 warm parchment + riveted dark brown border, Concept C style)
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 245 78 60 48)) 4 4 120 120 12
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 245 216 196 164)) 12 12 104 104 8
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 255 36 28 22), 5) 4 4 120 120 12
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 180 120 96 72), 3) 12 12 104 104 8
Save-Png $bmp $g "T_UI_SlotNormal"

# 3) T_UI_SlotActive (128x128 glowing mustard-gold selected hotbar slot!)
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 255 234 184 44)) 2 2 124 124 14
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 250 236 218 182)) 12 12 104 104 8
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 255 255 218 82), 5) 4 4 120 120 12
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 255 72 48 24), 3) 12 12 104 104 8
Save-Png $bmp $g "T_UI_SlotActive"

# 4) T_UI_SlotLegal (128x128 Rocket-Teal riveted steel slot for SEPET / LEGAL!)
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 245 58 128 124)) 4 4 120 120 10
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 245 104 142 138)) 12 12 104 104 7
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 255 34 52 54), 4) 4 4 120 120 10
foreach ($pt in @(@(16,16), @(106,16), @(16,106), @(106,106))) {
    $g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 220 42 74 72)), $pt[0], $pt[1], 7, 7)
}
Save-Png $bmp $g "T_UI_SlotLegal"

# 5) T_UI_PocketContraband (128x128 stitched canvas secret pocket with red-black hazard stripe!)
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
Fill-RoundRect $g (New-Object System.Drawing.SolidBrush (Col 245 212 190 156)) 6 8 116 112 10
# Red-black hazard top strip
$g.FillRectangle((New-Object System.Drawing.SolidBrush (Col 255 186 46 38)), 10, 10, 108, 16)
for ($sx = 10; $sx -lt 118; $sx += 20) {
    $x1 = [float]$sx; $x2 = [float]($sx + 8); $x3 = [float]($sx + 16)
    $pts = [System.Drawing.PointF[]]@(
        (New-Object System.Drawing.PointF($x1, 26.0)),
        (New-Object System.Drawing.PointF($x2, 10.0)),
        (New-Object System.Drawing.PointF($x3, 10.0)),
        (New-Object System.Drawing.PointF($x2, 26.0))
    )
    $g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 240 42 26 24)), $pts)
}
Draw-RoundRect $g (New-Object System.Drawing.Pen (Col 255 82 58 42), 4) 6 8 116 112 10
$dashPen = New-Object System.Drawing.Pen (Col 180 120 92 68), 2
$dashPen.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
Draw-RoundRect $g $dashPen 14 30 100 82 6
Save-Png $bmp $g "T_UI_PocketContraband"

# 6) Tool Icons (128x128 bold Hurda-Pop outlines)
$ink = New-Object System.Drawing.Pen (Col 255 32 24 20), 5
$woodB = New-Object System.Drawing.SolidBrush (Col 255 152 98 52)
$steelB = New-Object System.Drawing.SolidBrush (Col 255 148 156 164)
$rustB = New-Object System.Drawing.SolidBrush (Col 255 186 106 54)
$goldB = New-Object System.Drawing.SolidBrush (Col 255 234 186 48)
$redB = New-Object System.Drawing.SolidBrush (Col 255 206 52 44)
$tealB = New-Object System.Drawing.SolidBrush (Col 255 62 168 158)

# T_Icon_PickAxe
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.TranslateTransform(64, 64); $g.RotateTransform(-38)
$g.FillRectangle($woodB, -9, -28, 18, 86); $g.DrawRectangle($ink, -9, -28, 18, 86)
# Axe blade right + Pick spike left
$axePts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(0, -34)),
    (New-Object System.Drawing.PointF(42, -46)),
    (New-Object System.Drawing.PointF(44, -8)),
    (New-Object System.Drawing.PointF(0, -14))
)
$g.FillPolygon($steelB, $axePts); $g.DrawPolygon($ink, $axePts)
$pickPts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(0, -34)),
    (New-Object System.Drawing.PointF(-46, -20)),
    (New-Object System.Drawing.PointF(-36, -12)),
    (New-Object System.Drawing.PointF(0, -14))
)
$g.FillPolygon($steelB, $pickPts); $g.DrawPolygon($ink, $pickPts)
$g.FillRectangle($redB, -10, 26, 20, 18)
Save-Png $bmp $g "T_Icon_PickAxe"

# T_Icon_Hoe
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.TranslateTransform(64, 64); $g.RotateTransform(-38)
$g.FillRectangle($woodB, -7, -38, 14, 96); $g.DrawRectangle($ink, -7, -38, 14, 96)
$hoePts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(-6, -38)),
    (New-Object System.Drawing.PointF(38, -32)),
    (New-Object System.Drawing.PointF(34, -12)),
    (New-Object System.Drawing.PointF(10, -18)),
    (New-Object System.Drawing.PointF(-6, -24))
)
$g.FillPolygon($steelB, $hoePts); $g.DrawPolygon($ink, $hoePts)
Save-Png $bmp $g "T_Icon_Hoe"

# T_Icon_FishingRod
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$rodPen = New-Object System.Drawing.Pen (Col 255 152 98 52), 9
$g.DrawLine($rodPen, 24, 108, 92, 22)
$linePen = New-Object System.Drawing.Pen (Col 255 235 235 235), 3
$g.DrawLine($linePen, 92, 22, 92, 82)
$g.FillEllipse($redB, 82, 74, 20, 20); $g.DrawEllipse($ink, 82, 74, 20, 20)
$g.FillEllipse($steelB, 34, 82, 18, 18); $g.DrawEllipse($ink, 34, 82, 18, 18)
Save-Png $bmp $g "T_Icon_FishingRod"

# T_Icon_Flashlight
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.TranslateTransform(64, 64); $g.RotateTransform(-40)
$g.FillRectangle($steelB, -14, -10, 28, 56); $g.DrawRectangle($ink, -14, -10, 28, 56)
$headPts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(-16, -10)),
    (New-Object System.Drawing.PointF(-28, -36)),
    (New-Object System.Drawing.PointF(28, -36)),
    (New-Object System.Drawing.PointF(16, -10))
)
$g.FillPolygon($steelB, $headPts); $g.DrawPolygon($ink, $headPts)
$g.FillEllipse($goldB, -24, -44, 48, 16); $g.DrawEllipse($ink, -24, -44, 48, 16)
$g.FillRectangle($redB, -5, 4, 10, 14)
Save-Png $bmp $g "T_Icon_Flashlight"

# 7) Inventory Item Icons (Wood, Stone, Hay, Fish, GoldWatch, Ruby, Diamond, Coin)
# T_Icon_Wood
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
foreach ($off in @(@(24,58), @(58,58), @(41,30))) {
    $g.FillRectangle($woodB, $off[0], $off[1], 44, 34); $g.DrawRectangle($ink, $off[0], $off[1], 44, 34)
    $g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 204 156 102)), $off[0]-8, $off[1], 20, 34)
    $g.DrawEllipse($ink, $off[0]-8, $off[1], 20, 34)
}
Save-Png $bmp $g "T_Icon_Wood"

# T_Icon_Stone
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$st1 = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(20, 86)), (New-Object System.Drawing.PointF(34, 40)),
    (New-Object System.Drawing.PointF(74, 30)), (New-Object System.Drawing.PointF(104, 62)),
    (New-Object System.Drawing.PointF(92, 98)), (New-Object System.Drawing.PointF(40, 102))
)
$g.FillPolygon($steelB, $st1); $g.DrawPolygon($ink, $st1)
$g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 255 184 190 196)), [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(34, 40)), (New-Object System.Drawing.PointF(74, 30)), (New-Object System.Drawing.PointF(68, 64))
))
Save-Png $bmp $g "T_Icon_Stone"

# T_Icon_Hay
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.FillEllipse($goldB, 30, 20, 68, 88); $g.DrawEllipse($ink, 30, 20, 68, 88)
$g.FillRectangle($redB, 28, 56, 72, 16); $g.DrawRectangle($ink, 28, 56, 72, 16)
Save-Png $bmp $g "T_Icon_Hay"

# T_Icon_Fish
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.TranslateTransform(64, 64); $g.RotateTransform(-25)
$g.FillEllipse($tealB, -34, -22, 74, 44); $g.DrawEllipse($ink, -34, -22, 74, 44)
$tail = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(-30, 0)), (New-Object System.Drawing.PointF(-54, -22)), (New-Object System.Drawing.PointF(-54, 22))
)
$g.FillPolygon($tealB, $tail); $g.DrawPolygon($ink, $tail)
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 24 24 24)), 20, -8, 10, 10)
Save-Png $bmp $g "T_Icon_Fish"

# T_Icon_GoldWatch
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.FillRectangle($rustB, 46, 12, 36, 104); $g.DrawRectangle($ink, 46, 12, 36, 104)
$g.FillEllipse($goldB, 28, 28, 72, 72); $g.DrawEllipse($ink, 28, 28, 72, 72)
$g.FillEllipse((New-Object System.Drawing.SolidBrush (Col 255 244 236 212)), 40, 40, 48, 48)
$g.DrawLine($ink, 64, 64, 64, 46); $g.DrawLine($ink, 64, 64, 78, 64)
Save-Png $bmp $g "T_Icon_GoldWatch"

# T_Icon_Ruby
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$rubyPts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(64, 14)), (New-Object System.Drawing.PointF(102, 46)),
    (New-Object System.Drawing.PointF(94, 96)), (New-Object System.Drawing.PointF(64, 114)),
    (New-Object System.Drawing.PointF(34, 96)), (New-Object System.Drawing.PointF(26, 46))
)
$g.FillPolygon($redB, $rubyPts); $g.DrawPolygon($ink, $rubyPts)
$g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 220 255 128 140)), [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(64, 24)), (New-Object System.Drawing.PointF(84, 48)), (New-Object System.Drawing.PointF(64, 66)), (New-Object System.Drawing.PointF(44, 48))
))
Save-Png $bmp $g "T_Icon_Ruby"

# T_Icon_Diamond
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$diaPts = [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(36, 26)), (New-Object System.Drawing.PointF(92, 26)),
    (New-Object System.Drawing.PointF(112, 54)), (New-Object System.Drawing.PointF(64, 110)),
    (New-Object System.Drawing.PointF(16, 54))
)
$g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 255 236 96 42)), $diaPts); $g.DrawPolygon($ink, $diaPts)
$g.FillPolygon((New-Object System.Drawing.SolidBrush (Col 230 255 196 92)), [System.Drawing.PointF[]]@(
    (New-Object System.Drawing.PointF(44, 30)), (New-Object System.Drawing.PointF(84, 30)), (New-Object System.Drawing.PointF(64, 70))
))
Save-Png $bmp $g "T_Icon_Diamond"

# T_Icon_Coin
$c = New-Canvas 128 128; $bmp = $c[0]; $g = $c[1]
$g.FillEllipse($goldB, 16, 16, 96, 96); $g.DrawEllipse($ink, 16, 16, 96, 96)
$g.DrawEllipse((New-Object System.Drawing.Pen (Col 255 178 124 22), 5), 28, 28, 72, 72)
$f = New-Object System.Drawing.Font("Arial", 44, [System.Drawing.FontStyle]::Bold)
$g.DrawString("$", $f, (New-Object System.Drawing.SolidBrush (Col 255 132 82 14)), 42, 30)
Save-Png $bmp $g "T_Icon_Coin"
