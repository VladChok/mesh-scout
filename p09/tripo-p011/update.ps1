param(
  [ValidateSet('Prepare','Scratch','Apply','Rollback')][string]$Phase = 'Prepare',
  [string]$Transaction = (Join-Path $PSScriptRoot 'P011-prepared'),
  [switch]$OwnerApproved
)
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'MeshScout/extension'
$maya = Join-Path $env:USERPROFILE 'Documents/maya/2026/scripts'
$stage = Join-Path $PSScriptRoot '../tripo-p01/stage_browser.py'
$replace = @('manifest.json', 'popup.html', 'vendor/webglripper/webglripper.js')
$add = @('tripo-p01-worker.js', 'tripo-intake-core.js', 'tripo-intake-worker.js',
         'tripo-intake-page.js', 'tripo-intake.html', 'tripo-intake.css')
$Transaction = [IO.Path]::GetFullPath($Transaction)
$installedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'MeshScout'))
if ($Transaction -eq $installedRoot -or $Transaction.StartsWith($installedRoot + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
  throw 'The transaction must be outside the installed Mesh Scout directory'
}
$backup = Join-Path $Transaction 'backup'
$candidate = Join-Path $Transaction 'extension'
$manifest = Join-Path $Transaction 'prepared.json'

function Hash([string]$Path) {
  (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Plain([string]$Path) {
  $item = Get-Item -LiteralPath $Path -Force
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse point is outside update scope' }
  $item
}

function State([string]$Path) {
  if (-not (Test-Path -LiteralPath $Path)) { return $null }
  if ((Plain $Path).PSIsContainer) { throw 'Expected a regular file' }
  Hash $Path
}

function Cold {
  if (Get-Process -Name chrome,msedge,maya,blender -ErrorAction SilentlyContinue) {
    throw 'Close Chrome, Edge, Maya and Blender before changing the working profile'
  }
  if (Get-NetTCPConnection -State Listen | Where-Object LocalPort -in @(17553,17556,17557)) {
    throw 'Mesh Scout receivers must be stopped for cutover'
  }
}

function Verify-Cohort {
  $cohortFile = Join-Path $base 'recovery-machine-cohort.json'
  if ((State $cohortFile) -ne '4eab50f83275ea7f524b6c841e61095fbf25a343affc6528f26751871f9229c4') {
    throw 'The installed recovery cohort changed after preparation'
  }
  $pins = Get-Content -LiteralPath $cohortFile -Raw | ConvertFrom-Json
  foreach ($scope in @(@{root=$base; files=$pins.extensionFiles}, @{root=$maya; files=$pins.receiverFiles})) {
    foreach ($file in $scope.files.PSObject.Properties) {
      if ((State (Join-Path $scope.root $file.Name)) -ne $file.Value) { throw "Installed cohort drift · $($file.Name)" }
    }
  }
}

function Write-Existing([string]$Path, [byte[]]$Bytes, [string]$Expected) {
  $null = Plain $Path
  $file = [IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
  try {
    $saved = [IO.MemoryStream]::new()
    try {$file.CopyTo($saved); $original = $saved.ToArray()} finally {$saved.Dispose()}
    $old = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($original)).ToLowerInvariant()
    if ($old -ne $Expected) { throw 'Destination changed before the exclusive write' }
    try {
      $file.Position = 0
      $file.Write($Bytes)
      $file.SetLength($Bytes.Length)
      $file.Flush($true)
    } catch {
      $file.Position = 0
      $file.Write($original)
      $file.SetLength($original.Length)
      $file.Flush($true)
      throw
    }
  } finally {$file.Dispose()}
}

function Verify-Manifest($Rows) {
  if ($Rows.Count -ne 9 -or (Compare-Object ($Rows.name | Sort-Object) (($replace + $add) | Sort-Object))) {
    throw 'Unexpected update scope'
  }
  foreach ($row in $Rows) {
    if ((State (Join-Path $candidate $row.name)) -ne $row.after) { throw "Candidate changed · $($row.name)" }
    if ($row.name -in $replace -and ((State (Join-Path $backup $row.name)) -ne $row.before -or -not $row.sddl)) {
      throw "Backup changed · $($row.name)"
    }
    if (($row.name -in $add) -and ($null -ne $row.before -or $null -ne $row.sddl)) { throw 'Invalid added file declaration' }
  }
}

function Check-Tree([string]$Root, $Rows, [bool]$Scratch) {
  $null = Plain $Root
  $null = Plain (Join-Path $Root 'vendor')
  $null = Plain (Join-Path $Root 'vendor/webglripper')
  foreach ($row in $Rows) {
    $dest = Join-Path $Root $row.name
    $value = State $dest
    if ($value -ne $row.before -and $value -ne $row.after) { throw "Destination changed · $($row.name)" }
    if (-not $Scratch -and $row.before -and (Get-Acl -LiteralPath $dest).Sddl -ne $row.sddl) {
      throw "File ACL changed · $($row.name)"
    }
  }
}

function Set-Row([string]$Root, $Row, [bool]$ToCandidate) {
  $dest = Join-Path $Root $Row.name
  $wanted = if ($ToCandidate) { $Row.after } else { $Row.before }
  $expected = if ($ToCandidate) { $Row.before } else { $Row.after }
  $value = State $dest
  if ($value -eq $wanted) { return }
  if ($value -ne $expected) { throw "Destination changed · $($Row.name)" }
  if (-not $wanted) {
    # Removal is limited to an unchanged file created by the candidate.
    $owned = [IO.File]::Open($dest,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Delete)
    try {
      $read = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($owned)).ToLowerInvariant()
      if ($read -ne $expected) { throw 'Rollback refused foreign bytes' }
      [IO.File]::Delete($dest)
    } finally {$owned.Dispose()}
  } else {
    $source = Join-Path ($ToCandidate ? $candidate : $backup) $Row.name
    if ((State $source) -ne $wanted) { throw 'Source changed during transaction' }
    $bytes = [IO.File]::ReadAllBytes($source)
    if ($value) { Write-Existing $dest $bytes $expected }
    else {
      $temp = Join-Path (Split-Path $dest -Parent) ('.mesh-scout-' + [Guid]::NewGuid().ToString('N'))
      try {
        [IO.File]::WriteAllBytes($temp,$bytes)
        [IO.File]::Move($temp,$dest)
      } finally { if (Test-Path -LiteralPath $temp) { [IO.File]::Delete($temp) } }
    }
  }
  if ((State $dest) -ne $wanted) { throw "Readback mismatch · $($Row.name)" }
}

if ($Phase -eq 'Prepare') {
  if (Test-Path -LiteralPath $Transaction) { throw 'Choose a fresh transaction directory' }
  New-Item -ItemType Directory -Path $Transaction | Out-Null
  & py -3 -B $stage --installed $base --maya-scripts $maya --out $candidate
  if ($LASTEXITCODE -ne 0) { throw 'Installed cohort failed the staging check' }
  $rows = foreach ($name in $replace + $add) {
    $source = Join-Path $base $name
    $before = State $source
    $security = $null
    if ($name -in $replace) {
      if (-not $before) { throw 'Missing installed file' }
      $dest = Join-Path $backup $name
      New-Item -Force -ItemType Directory -Path (Split-Path $dest -Parent) | Out-Null
      [IO.File]::Copy($source,$dest,$false)
      $security = (Get-Acl -LiteralPath $source).Sddl
      if ($before -ne (Hash $dest) -or $before -ne (State $source)) { throw 'Backup readback mismatch' }
    } elseif ($before) { throw "Unexpected existing file · $name" }
    [ordered]@{name=$name; before=$before; after=(Hash (Join-Path $candidate $name)); sddl=$security}
  }
  [IO.File]::WriteAllText($manifest,($rows | ConvertTo-Json -Depth 4))
  Verify-Manifest $rows
  Write-Output 'PREPARED · backup and staged bytes verified'
  return
}

$rows = @(Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json)
Verify-Manifest $rows
$scratch = $Phase -eq 'Scratch'
if ($scratch) {
  $root = Join-Path $Transaction ('rehearsal-' + [Guid]::NewGuid().ToString('N'))
  foreach ($row in ($rows | Where-Object before)) {
    $copy = Join-Path $root $row.name
    New-Item -Force -ItemType Directory -Path (Split-Path $copy -Parent) | Out-Null
    [IO.File]::Copy((Join-Path $backup $row.name),$copy,$false)
  }
  $scratchACL = @{}
  foreach ($name in $replace) { $scratchACL[$name] = (Get-Acl -LiteralPath (Join-Path $root $name)).Sddl }
} else {
  if (-not $OwnerApproved) { throw 'Owner confirmation is required for the working profile' }
  Cold
  Verify-Cohort
  $root = $base
}
$lock = [IO.File]::Open((Join-Path $Transaction 'transaction.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
try {
  Check-Tree $root $rows $scratch
  if ($Phase -in @('Scratch','Apply')) {
    $applied = [Collections.Generic.List[object]]::new()
    try {
      foreach ($row in $rows) {
        if (-not $scratch) { Cold }
        Set-Row $root $row $true
        $applied.Add($row)
      }
      Check-Tree $root $rows $scratch
      if (-not $scratch) { Verify-Cohort }
    } catch {
      $applied.Reverse()
      foreach ($row in $applied) { Set-Row $root $row $false }
      throw
    }
  }
  if ($Phase -in @('Scratch','Rollback')) {
    $reverse = [array]$rows.Clone()
    [array]::Reverse($reverse)
    foreach ($row in $reverse) {
      if (-not $scratch) { Cold }
      Set-Row $root $row $false
    }
    Check-Tree $root $rows $scratch
    if (-not $scratch) { Verify-Cohort }
  }
  if ($scratch) {
    foreach ($name in $replace) {
      if ((Get-Acl -LiteralPath (Join-Path $root $name)).Sddl -ne $scratchACL[$name]) { throw 'Scratch ACL mismatch' }
    }
  }
  Write-Output "$($Phase.ToUpperInvariant()) PASS"
} finally {$lock.Dispose()}
