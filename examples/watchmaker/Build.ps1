param(
    [Parameter(Mandatory=$true)][string]$UpstreamPath,
    [string]$ShapeRelayRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
    [string]$Python = 'python',
    [string]$OcioConfig = ''
)
$ErrorActionPreference='Stop'
$root = (Resolve-Path $PSScriptRoot).Path
$UpstreamPath = (Resolve-Path -LiteralPath $UpstreamPath).Path
if ($OcioConfig) { $OcioConfig = (Resolve-Path -LiteralPath $OcioConfig).Path }
if (Test-Path -LiteralPath $Python -PathType Leaf) { $Python = (Resolve-Path -LiteralPath $Python).Path }
$shape = (Resolve-Path $ShapeRelayRoot).Path
foreach ($dir in @('build','assets','scratch','receipts','evidence\generated')) {
    if (Test-Path -LiteralPath (Join-Path $root $dir)) { throw "Existing generated $dir. Use a fresh worktree/example copy; no overwrites or cleanup." }
}
Push-Location -LiteralPath $root
try {
    function Run-Step { param([string[]]$ArgsArray) & $Python -X utf8 -B @ArgsArray; if ($LASTEXITCODE -ne 0) { throw "Step failed: $($ArgsArray[0])" } }
    Run-Step -ArgsArray @('prepare_upstream.py','--source',$UpstreamPath)
    New-Item -ItemType Directory -Path 'evidence\generated' | Out-Null
    Run-Step -ArgsArray @('src/author_geometry_native.py')
    Run-Step -ArgsArray @('src/build_exact_stock_lathe.py','--shaperelay',$shape)
    Run-Step -ArgsArray @('src/author_motion_native.py','--upstream','upstream/scenes/show_watchmaker','--geometry','build/geometry.usdc','--out','build/animation.usdc','--receipt','evidence/generated/animation-receipt.json')
    Run-Step -ArgsArray @('src/author_watchmaker_looks.py')
    Run-Step -ArgsArray @('src/author_watchmaker_s3.py')
    Run-Step -ArgsArray @('src/integrate_stock.py')
    Run-Step -ArgsArray @('src/seal_stage.py')
    Run-Step -ArgsArray @('src/create_4k.py')
    if ($OcioConfig) { Run-Step -ArgsArray @('src/bake_watchmaker_agx.py','--config',$OcioConfig) }
    Write-Output 'CPU build and structural checks complete. Actual OVRTX GPU rendering is a separate, explicitly invoked step.'
} finally { Pop-Location }