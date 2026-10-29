param(
  [Parameter(Mandatory = $true)][string]$InputFile,
  [string]$Formats = 'BLEND,FBX',
  [string]$OutputDir = ''
)
$ErrorActionPreference = 'Stop'
try {
  $inputFull = (Resolve-Path -LiteralPath $InputFile).Path
  if (-not (Test-Path -LiteralPath $inputFull -PathType Leaf)) { throw 'Input file does not exist.' }
  $root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
  $converter = Join-Path $root 'blender\mesh_scout_bridge\converter.py'
  if (-not (Test-Path -LiteralPath $converter)) { throw "Missing converter.py: $converter" }
  if (-not $OutputDir) { $OutputDir = Join-Path $env:USERPROFILE 'Documents\MeshScoutConverted' }
  [System.IO.Directory]::CreateDirectory($OutputDir) | Out-Null

  $candidates = @()
  if ($env:MESH_SCOUT_BLENDER) { $candidates += $env:MESH_SCOUT_BLENDER }
  if ($env:BLENDER_EXE) { $candidates += $env:BLENDER_EXE }
  $cmd = Get-Command blender.exe -ErrorAction SilentlyContinue
  if ($cmd) { $candidates += $cmd.Source }
  $blenderHome = Join-Path $env:ProgramFiles 'Blender Foundation'
  if (Test-Path -LiteralPath $blenderHome) {
    # Typical Blender Foundation\Blender 4.5\blender.exe layout.
    $candidates += (Get-ChildItem -LiteralPath $blenderHome -Filter blender.exe -File -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
  }
  $blender = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
  if (-not $blender) {
    throw 'blender.exe not found. Set MESH_SCOUT_BLENDER to the full path of blender.exe.'
  }
  Write-Host ('Blender: ' + $blender) -ForegroundColor Cyan
  Write-Host ('Input:   ' + $inputFull)
  Write-Host ('Output:  ' + $OutputDir)
  Write-Host ('Formats: ' + $Formats)
  & $blender '--background' '--factory-startup' '--disable-autoexec' '--python' $converter '--' '--input' $inputFull '--out-dir' $OutputDir '--formats' $Formats
  if ($LASTEXITCODE -ne 0) { throw ('Blender exited with code ' + $LASTEXITCODE) }
  Write-Host 'Done. Converted files saved under MeshScoutConverted.' -ForegroundColor Green
  exit 0
} catch {
  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
  exit 1
}
