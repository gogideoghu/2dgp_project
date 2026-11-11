Add-Type -AssemblyName System.Drawing
if ((Get-Content "$PSScriptRoot/../atlas_manifest.json" -Raw | ConvertFrom-Json).dummy.version -eq 2) {
 throw 'Uniform atlas: edit tools/atlas_sources/recipe.json and run build_uniform_atlases.ps1 instead.'
}

$root = Split-Path -Parent $PSScriptRoot
$sources = @{
    gauntlet_idle = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-0a90d357-8621-4ecd-aeb3-eb8cd7344f9d.png'
    gauntlet_walk = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-3d7ed3f3-a38e-425b-84cb-2048f1a1b76d.png'
    gauntlet_actions = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-e00d74e6-a050-430a-946c-8a7bc0c9b15b.png'
    gauntlet_combat = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-701c6174-f1c0-4509-9a1d-db69259ca68d.png'
    shock_idle = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-02c290c7-0699-4f26-a2c1-abbf8c174f34.png'
    shock_walk = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-974f943a-915c-4076-8945-2d6ba0ce4974.png'
    shock_actions = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-f65691b6-ec78-4eb5-a209-ae55013af7b5.png'
    shock_combat = 'C:\Users\ryz\AppData\Local\Temp\codex-clipboard-cd14a62c-d6ab-4a7d-a0b3-aae843d20588.png'
}

function Get-SourcePath($value) {
    if ($sources.ContainsKey($value)) { return $sources[$value] }
    return Join-Path $root $value
}

function Read-Sheet($path, $removeWhite) {
    $source = [System.Drawing.Bitmap]::FromFile($path)
    $sheet = New-Object System.Drawing.Bitmap($source.Width, $source.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($sheet)
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $graphics.DrawImageUnscaled($source, 0, 0)
    $graphics.Dispose(); $source.Dispose()
    if ($removeWhite) {
        for ($y = 0; $y -lt $sheet.Height; $y++) {
            for ($x = 0; $x -lt $sheet.Width; $x++) {
                $pixel = $sheet.GetPixel($x, $y)
                if ($pixel.R -ge 248 -and $pixel.G -ge 248 -and $pixel.B -ge 248) {
                    $sheet.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(0, $pixel.R, $pixel.G, $pixel.B))
                }
            }
        }
    }
    return $sheet
}

$characters = @{
    dummy = @(
        @{key='idle'; source='dummy_idle.png'; x=0; top=0; white=$false},
        @{key='walk'; source='dummy.png'; x=1200; top=0; white=$false},
        @{key='actions'; source='dummy_actions.png'; x=0; top=1600; white=$false},
        @{key='combat'; source='dummy_combat.png'; x=1800; top=1600; white=$false})
    chain = @(
        @{key='idle'; source='chain_idle.png'; x=0; top=0; white=$false},
        @{key='walk'; source='chain.png'; x=1200; top=0; white=$false},
        @{key='actions'; source='chain_actions.png'; x=0; top=1600; white=$false},
        @{key='combat'; source='chain_combat.png'; x=1800; top=1600; white=$false},
        @{key='air_combat'; source='chain_air_combat.png'; x=0; top=2601; white=$false})
    tail = @(
        @{key='idle'; source='tail_idle.png'; x=0; top=0; white=$false},
        @{key='walk'; source='tail.png'; x=1200; top=0; white=$false},
        @{key='hook'; source='tail_grapple_hook.png'; x=1200; top=1050; white=$false},
        @{key='actions'; source='tail_actions.png'; x=0; top=2040; white=$false},
        @{key='combat'; source='tail_combat.png'; x=1800; top=2040; white=$false},
        @{key='air_combat'; source='tail_air_combat.png'; x=0; top=3043; white=$false},
        @{key='skill'; source='tail_grapple_cast.png'; x=1800; top=3043; white=$false})
    gauntlet = @(
        @{key='idle'; source='gauntlet_idle'; x=0; top=0; white=$true},
        @{key='walk'; source='gauntlet_walk'; x=600; top=0; white=$true},
        @{key='actions'; source='gauntlet_actions'; x=0; top=800; white=$true},
        @{key='combat'; source='gauntlet_combat'; x=1150; top=800; white=$true})
    shock = @(
        @{key='idle'; source='shock_idle'; x=0; top=0; white=$true},
        @{key='walk'; source='shock_walk'; x=600; top=0; white=$true},
        @{key='actions'; source='shock_actions'; x=0; top=800; white=$true},
        @{key='combat'; source='shock_combat'; x=1150; top=800; white=$true})
}

$manifest = @{}
foreach ($name in $characters.Keys) {
    $entries = $characters[$name]
    $prepared = @()
    $atlasWidth = 0; $atlasHeight = 0
    foreach ($entry in $entries) {
        $sheet = Read-Sheet (Get-SourcePath $entry.source) $entry.white
        $prepared += @{ entry=$entry; bitmap=$sheet }
        $atlasWidth = [Math]::Max($atlasWidth, $entry.x + $sheet.Width)
        $atlasHeight = [Math]::Max($atlasHeight, $entry.top + $sheet.Height)
    }
    $atlas = New-Object System.Drawing.Bitmap($atlasWidth, $atlasHeight, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($atlas)
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $sheets = @{}
    foreach ($item in $prepared) {
        $entry = $item.entry; $sheet = $item.bitmap
        $graphics.DrawImageUnscaled($sheet, $entry.x, $entry.top)
        $sheets[$entry.key] = @{ x=$entry.x; top=$entry.top; width=$sheet.Width; height=$sheet.Height; bottom=$atlasHeight-$entry.top-$sheet.Height }
        $sheet.Dispose()
    }
    $graphics.Dispose()
    $atlas.Save((Join-Path $root ($name + '_atlas.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $atlas.Dispose()
    $manifest[$name] = @{ width=$atlasWidth; height=$atlasHeight; sheets=$sheets }
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -Encoding utf8 (Join-Path $root 'atlas_manifest.json')
