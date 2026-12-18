# Run in PowerShell. Requires uv and Windows x64.
[CmdletBinding()]
param([switch]$ModelOnly, [switch]$Workcell)
$ErrorActionPreference = "Stop"
if ($ModelOnly -and $Workcell) {throw "Choose one setup mode."}
function Install-RelayEnvironment([string]$Directory, [string[]]$Sets) {
    $python = Join-Path $Directory "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) {
        uv venv --python 3.13 $Directory
        if ($LASTEXITCODE) {throw "Failed to create $Directory."}
    }
    $packages = @()
    foreach ($set in $Sets) { $packages += @("-r","requirements/$set.txt") }
    uv pip install --python $python @packages
    if ($LASTEXITCODE) {throw "Failed to install packages in $Directory."}
}
Push-Location $PSScriptRoot
try {
    Get-Command uv -ErrorAction Stop | Out-Null
    if (-not (Test-Path -LiteralPath ".\sculta-0.4.7\sculta.exe")) {
        $download = New-TemporaryFile
        try {
            $url = 'https://github.com/wrong-nebula/sculta/releases/download/v0.4.7/sculta-windows-x86_64.zip'
            Invoke-WebRequest -Uri $url -OutFile $download.FullName -UseBasicParsing
            if ((Get-FileHash -LiteralPath $download.FullName).Hash -ne 'E3219806D314595138A8CBA5AB9CBEE6C8DC3F2D212CEAA5BBFF75808EB30EEA') {
                throw "Unexpected Sculta archive digest."
            }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory($download.FullName,(Join-Path $PSScriptRoot 'sculta-0.4.7'))
        } finally { Remove-Item -LiteralPath $download.FullName }
    }
    $model = @('model')
    $rtx = @('rtx')
    if ($Workcell) { $model += 'assembly'; $rtx += 'workcell' }
    Install-RelayEnvironment '.model-env' $model
    if (-not $ModelOnly) { Install-RelayEnvironment '.venv' $rtx }
    if ($Workcell) { Install-RelayEnvironment '.cad-env' @('cad') }
    if ($ModelOnly) {
        Write-Host 'USD export ready. Try .\shaperelay.cmd make examples\dial.sculta --name dial --usd-only'
    } else {
        Write-Host 'Render your first image with NVIDIA Omniverse (OVStage + OVRTX):'
        Write-Host '.\shaperelay.cmd make examples\dial.sculta --name dial'
    }
} finally { Pop-Location }
