$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = Split-Path -Parent $PSScriptRoot
$manifest = Get-Content "$root/atlas_manifest.json" -Raw | ConvertFrom-Json
New-Item -ItemType Directory -Force "$root/build/animation-audit" | Out-Null
foreach ($name in 'dummy','chain','tail','gauntlet','shock') {
    $src = [Drawing.Bitmap]::FromFile("$root/${name}_atlas.png")
    $entries = @($manifest.$name.frames.psobject.Properties)
    $dst = New-Object Drawing.Bitmap(1200, ([int][Math]::Ceiling($entries.Count / 6.0) * 190))
    $g = [Drawing.Graphics]::FromImage($dst)
    $g.Clear([Drawing.Color]::FromArgb(40,45,55))
    $font = New-Object Drawing.Font('Arial',10)
    for ($i=0; $i -lt $entries.Count; $i++) {
        $f=$entries[$i].Value
        if($manifest.$name.version -eq 2) {
            $b=$manifest.$name.content_bounds.($entries[$i].Name)
            $f=@(($f[0]+[int][Math]::Floor($b[0])),($f[1]+[int][Math]::Floor($b[1])),([int][Math]::Ceiling($b[2])+1),([int][Math]::Ceiling($b[3])+1))
        }
        $x=($i % 6)*200; $y=[Math]::Floor($i/6)*190
        $scale=[Math]::Min(190.0/$f[2],155.0/$f[3])
        $rect=New-Object Drawing.Rectangle(($x+5),($y+25),([int]($f[2]*$scale)),([int]($f[3]*$scale)))
        $g.DrawImage($src,$rect,[single]$f[0],[single]($src.Height-$f[1]-$f[3]),[single]$f[2],[single]$f[3],[Drawing.GraphicsUnit]::Pixel)
        $g.DrawString($entries[$i].Name,$font,[Drawing.Brushes]::White,[single]($x+5),[single]$y)
    }
    $dst.Save("$root/build/animation-audit/$name.png")
    $font.Dispose(); $g.Dispose(); $dst.Dispose(); $src.Dispose()
}
