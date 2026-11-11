Add-Type -AssemblyName System.Drawing
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}

$root = Split-Path -Parent $PSScriptRoot
$temp = [IO.Path]::GetTempPath()
$manifest = Get-Content (Join-Path $root 'atlas_manifest.json') -Raw | ConvertFrom-Json
$padding = 64

function Old-Atlas($name) {
    $path = Join-Path $root "${name}_source.png"
    return [System.Drawing.Bitmap]::FromFile($path)
}

function Build-Frames($name, $source, $data) {
    $items = New-Object System.Collections.Generic.List[object]
    foreach ($group in 'idle', 'walk', 'actions', 'combat') {
        $index = 0
        $rectangles = $data[$group]
        if ($group -eq 'idle') { $rectangles = ,$data[$group] }
        if ($group -eq 'walk') { $rectangles = $rectangles[0..5] }
        foreach ($rect in $rectangles) {
            $items.Add([pscustomobject]@{ Key="$group.$index"; X=[int]$rect[0]; Y=[int]$rect[1]; W=[int]$rect[2]; H=[int]$rect[3] })
            $index++
        }
    }
    $x = $padding; $y = $padding; $rowHeight = 0
    foreach ($item in $items) {
        if ($x + $item.W + $padding -gt 4096) { $x = $padding; $y += $rowHeight + 2 * $padding; $rowHeight = 0 }
        $item | Add-Member PackedX $x
        $item | Add-Member PackedTop $y
        $x += $item.W + 2 * $padding
        $rowHeight = [Math]::Max($rowHeight, $item.H)
    }
    $height = $y + $rowHeight + $padding
    $atlas = New-Object System.Drawing.Bitmap(4096, $height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($atlas)
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $frames = [ordered]@{}
    foreach ($item in $items) {
        $baseWidth = if ($name -eq 'gauntlet') {2151} else {2167}
        $baseHeight = if ($name -eq 'gauntlet') {1364} else {1371}
        $sourceRect = New-Object System.Drawing.Rectangle([int]($item.X*$source.Width/$baseWidth), [int]($item.Y*$source.Height/$baseHeight), [int]($item.W*$source.Width/$baseWidth), [int]($item.H*$source.Height/$baseHeight))
        $destination = New-Object System.Drawing.Rectangle($item.PackedX, $item.PackedTop, $item.W, $item.H)
        $graphics.DrawImage($source, $destination, $sourceRect, [System.Drawing.GraphicsUnit]::Pixel)
        $frames[$item.Key] = @([int]$item.PackedX, [int]($height - $item.PackedTop - $item.H), [int]$item.W, [int]$item.H)
    }
    $graphics.Dispose()
    $atlas.Save((Join-Path $root "${name}_atlas.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    $atlas.Dispose()
    $manifest.$name.frames = [pscustomobject]$frames
    $manifest.$name.width = 4096
    $manifest.$name.height = $height
}

# Source rectangles are hand-fitted to the actual silhouettes, unlike the old
# uniform grid that sliced poses at their cell boundaries. Coordinates are top-left.
$walk = @(@(25,0,180,280),@(195,0,180,280),@(350,0,170,280),@(505,0,180,280),@(660,0,180,280),@(810,0,197,280),
          @(25,280,175,279),@(190,280,185,279),@(350,280,175,279),@(515,280,180,279),@(670,280,185,279),@(825,280,182,279))
$actions = @(@(70,0,150,220),@(300,0,175,220),@(550,0,160,220),@(775,0,190,220),
             @(65,205,165,205),@(315,205,170,205),@(545,205,175,205),@(765,205,205,205),
             @(35,395,210,166),@(270,395,215,166),@(515,395,230,166),@(770,395,220,166))
$combat = @(@(30,800,220,205),@(265,800,235,205),@(495,800,285,205),@(775,800,230,205),
            @(20,1000,245,205),@(280,1000,235,205),@(540,1000,195,205),@(765,1000,220,205),
            @(35,1195,185,169),@(285,1195,185,169),@(535,1195,205,169),@(750,1195,251,169))

$gauntlet = @{ idle=@(@(0,0,447,636)); walk=$walk; actions=$actions; combat=$combat }
$shock = @{ idle=@(@(0,0,481,655)); walk=$walk; actions=$actions; combat=$combat }
foreach ($rect in $walk) { $rect[0] += 600 }
foreach ($rect in $actions) { $rect[1] += 800 }
foreach ($rect in $combat) { $rect[0] += 1150 }
# SHOCK was supplied with the combat sheet twice; use its walking poses as
# neutral movement fallbacks until a dedicated movement sheet is available.
$shock.actions = @($walk[0],$walk[3],$walk[0],$walk[0],$walk[0],$walk[0],$walk[3],$walk[3],$walk[3],$walk[4],$walk[5],$walk[0])
foreach ($entry in @(@('gauntlet',$gauntlet), @('shock',$shock))) {
    $source = Old-Atlas $entry[0]
    Build-Frames $entry[0] $source $entry[1]
    $source.Dispose()
}
$manifest | ConvertTo-Json -Depth 7 | Set-Content -Encoding utf8 (Join-Path $root 'atlas_manifest.json')
