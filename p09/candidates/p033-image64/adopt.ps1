param([ValidateSet('Prepare','Scratch','Apply')][string]$Phase='Prepare')
$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$proposal=Get-Content -Raw -LiteralPath (Join-Path $taskRoot 'proposal.json') | ConvertFrom-Json
$expected=@('extension/direct-bridge.js','extension/review-controller.js','extension/p03-review-content.js',
 'extension/vendor/webglripper/webglripper.js','extension/recovery-machine.js','extension/review-retirement.js',
 'extension/recovery-machine-cohort.json','maya/mesh_scout_receiver.py')
$keys=@($proposal.targets | ForEach-Object { $_.domain+'/'+$_.file })
if (@(Compare-Object ($expected|Sort-Object) ($keys|Sort-Object)).Count -or $keys.Count -ne 8) {throw 'Unexpected update scope'}
$realRoots=@{
 extension=(Join-Path $env:LOCALAPPDATA 'MeshScout/extension')
 maya=(Join-Path $env:USERPROFILE 'Documents/maya/2026/scripts')
}
function Digest([string]$p) {(Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLowerInvariant()}
function Write-Existing([string]$p,[byte[]]$bytes,[string]$expectedBefore) {
 if ((Get-Item -LiteralPath $p).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Reparse target'}
 $stream=[IO.File]::Open($p,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 try {
  $old=[IO.MemoryStream]::new()
  try {$stream.CopyTo($old);$original=$old.ToArray()} finally {$old.Dispose()}
  $hash=[Security.Cryptography.SHA256]::Create()
  try {$observed=[Convert]::ToHexString($hash.ComputeHash($original)).ToLowerInvariant()} finally {$hash.Dispose()}
  if ($observed -ne $expectedBefore) {throw 'Target changed before exclusive write'}
  try {
   $stream.Position=0
   $stream.Write($bytes,0,$bytes.Length)
   $stream.SetLength($bytes.Length)
   $stream.Flush($true)
  } catch {
   # The original bytes belong to this still-exclusive handle. No concurrent writer is overwritten.
   $stream.Position=0
   $stream.Write($original,0,$original.Length)
   $stream.SetLength($original.Length)
   $stream.Flush($true)
   throw
  }
 } finally {$stream.Dispose()}
}
function Restore-Owned([string]$p,[byte[]]$original,[string]$before,[string]$after) {
 $current=Digest $p
 if ($current -eq $before) {return}
 if ($current -ne $after) {throw 'Rollback conflict; external bytes preserved'}
 Write-Existing $p $original $after
 if ((Digest $p) -ne $before) {throw 'Rollback verification failed'}
}
$backup=Join-Path $taskRoot 'backup'
if ($Phase -eq 'Scratch') {
 $scratch=Join-Path $taskRoot ('scratch-'+[Guid]::NewGuid().ToString('N'))
 [IO.Directory]::CreateDirectory($scratch)|Out-Null
 $prefix=[IO.Path]::GetFullPath($taskRoot)+[IO.Path]::DirectorySeparatorChar
 if (-not [IO.Path]::GetFullPath($scratch).StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {throw 'Scratch scope'}
 foreach($row in $proposal.targets) {
  $source=Join-Path $realRoots[$row.domain] $row.file
  if ((Digest $source) -ne $row.before) {throw 'Installed baseline drift'}
  $p=Join-Path $scratch ($row.domain+'/'+$row.file)
  [IO.Directory]::CreateDirectory((Split-Path $p -Parent))|Out-Null
  [IO.File]::Copy($source,$p,$false)
  $acl=(Get-Acl -LiteralPath $p).Sddl
  $candidate=Join-Path $taskRoot (($row.domain -eq 'maya' ? 'backend' : 'extension')+'/'+$row.file)
  if ((Digest $candidate) -ne $row.after) {throw 'Candidate drift'}
  Write-Existing $p ([IO.File]::ReadAllBytes($candidate)) $row.before
  if ((Digest $p) -ne $row.after) {throw 'Scratch apply mismatch'}
  Write-Existing $p ([IO.File]::ReadAllBytes($source)) $row.after
  if ((Digest $p) -ne $row.before -or (Get-Acl -LiteralPath $p).Sddl -ne $acl) {throw 'Scratch rollback mismatch'}
 }
 # A pre-commit conflict must never become ours to roll back.
 $conflict=Join-Path $scratch 'external-change.txt'
 [IO.File]::WriteAllText($conflict,'original')
 $before=Digest $conflict
 [IO.File]::WriteAllText($conflict,'external-before')
 $external=Digest $conflict
 try {Write-Existing $conflict ([Text.Encoding]::UTF8.GetBytes('candidate')) $before;throw 'Expected prewrite refusal'} catch {
  if ((Digest $conflict) -ne $external) {throw 'Prewrite conflict overwritten'}
 }
 [IO.File]::WriteAllText($conflict,'original')
 Write-Existing $conflict ([Text.Encoding]::UTF8.GetBytes('candidate')) $before
 $after=Digest $conflict
 [IO.File]::WriteAllText($conflict,'external-after')
 $external=Digest $conflict
 try {Restore-Owned $conflict ([Text.Encoding]::UTF8.GetBytes('original')) $before $after;throw 'Expected rollback refusal'} catch {
  if ((Digest $conflict) -ne $external) {throw 'Postwrite conflict overwritten'}
 }
 [IO.File]::WriteAllText((Join-Path $taskRoot 'scratch-result.json'),'{"status":"PASS","targets":8,"apply_rollback_acl_verified":true,"installed_writes":0}')
 Write-Output 'PASS scratch apply/rollback and ACL preservation, eight targets'
 exit
}
if ($Phase -eq 'Prepare') {
 if (Test-Path -LiteralPath $backup) {throw 'Backup already exists; preserve it'}
 [IO.Directory]::CreateDirectory($backup)|Out-Null
 $records=@()
 foreach($row in $proposal.targets) {
  $p=Join-Path $realRoots[$row.domain] $row.file
  if ((Digest $p) -ne $row.before) {throw 'Installed baseline drift'}
  $dest=Join-Path $backup ($row.domain+'/'+$row.file)
  [IO.Directory]::CreateDirectory((Split-Path $dest -Parent))|Out-Null
  [IO.File]::Copy($p,$dest,$false)
  if ((Digest $dest) -ne $row.before -or (Digest $p) -ne $row.before) {throw 'Backup readback mismatch'}
  $records+=@{domain=$row.domain;file=$row.file;sha=$row.before;sddl=(Get-Acl -LiteralPath $p).Sddl}
 }
 $state=@{status='PREPARED';proposalSHA=(Digest (Join-Path $taskRoot 'proposal.json'));files=$records}
 [IO.File]::WriteAllText((Join-Path $backup 'manifest.private.json'),($state|ConvertTo-Json -Depth 8))
 Write-Output 'PASS backup eight files with original ACL descriptors; no installed writes'
 exit
}
# Apply is a separately invoked cold operation after the owner protects the scene and switches Off.
$gate=Get-Content -Raw -LiteralPath (Join-Path $taskRoot 'owner-cold-gate.private.json')|ConvertFrom-Json
if ($gate.MayaNormallyClosed -ne $true -or $gate.MeshScoutOff -ne $true -or $gate.NoOperations -ne $true) {throw 'Owner cold gate missing'}
$manifest=Get-Content -Raw -LiteralPath (Join-Path $backup 'manifest.private.json')|ConvertFrom-Json
if ($manifest.status -ne 'PREPARED' -or $manifest.proposalSHA -ne (Digest (Join-Path $taskRoot 'proposal.json'))) {throw 'Backup proposal mismatch'}
function Cold-Gate {
 if (@(Get-Process | Where-Object ProcessName -eq 'maya').Count) {throw 'Maya is open'}
 if (@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -eq 17556).Count) {throw 'Receiver port is occupied'}
}
Cold-Gate
$written=@()
try {
 foreach($row in $proposal.targets) {
  Cold-Gate
  $p=Join-Path $realRoots[$row.domain] $row.file
  $saved=@($manifest.files|Where-Object { $_.domain -eq $row.domain -and $_.file -eq $row.file })
  if ($saved.Count -ne 1 -or (Get-Acl -LiteralPath $p).Sddl -ne $saved[0].sddl -or (Digest $p) -ne $row.before) {throw 'Original bytes or ACL drift'}
  $candidate=Join-Path $taskRoot (($row.domain -eq 'maya' ? 'backend' : 'extension')+'/'+$row.file)
  if ((Digest $candidate) -ne $row.after) {throw 'Candidate drift'}
  Write-Existing $p ([IO.File]::ReadAllBytes($candidate)) $row.before
  $written+=,$row
  if ((Get-Acl -LiteralPath $p).Sddl -ne $saved[0].sddl) {throw 'Target ACL changed'}
  if ((Digest $p) -ne $row.after) {throw 'Installed readback mismatch'}
 }
 Cold-Gate
 foreach($row in $proposal.targets) {
  $p=Join-Path $realRoots[$row.domain] $row.file
  $saved=@($manifest.files|Where-Object { $_.domain -eq $row.domain -and $_.file -eq $row.file })
  if ((Digest $p) -ne $row.after -or (Get-Acl -LiteralPath $p).Sddl -ne $saved[0].sddl) {throw 'Final installed bytes or ACL drift'}
 }
 $cohort=Get-Content -Raw -LiteralPath (Join-Path $realRoots.extension 'recovery-machine-cohort.json')|ConvertFrom-Json
 foreach($domain in @('extension','maya')) {
  $group=if($domain -eq 'extension'){$cohort.extensionFiles}else{$cohort.receiverFiles}
  foreach($entry in $group.PSObject.Properties) {
   if ((Digest (Join-Path $realRoots[$domain] $entry.Name)) -ne $entry.Value) {throw 'Final cohort member drift'}
  }
 }
 [IO.File]::WriteAllText((Join-Path $backup 'after.private.json'),'{"status":"INSTALLED_SHA_ACL_PASS","targets":8,"MayaSend":0,"database_mutations":0}')
 Write-Output 'INSTALLED_SHA_ACL_PASS eight files'
} catch {
 $failure=$_
 $conflicts=@()
 foreach($row in $written) {
  try {
   $p=Join-Path $realRoots[$row.domain] $row.file
   $before=Join-Path $backup ($row.domain+'/'+$row.file)
   if ((Digest $before) -ne $row.before) {throw 'Rollback backup drift'}
   Restore-Owned $p ([IO.File]::ReadAllBytes($before)) $row.before $row.after
  } catch {$conflicts+=,$row.file}
 }
 if ($conflicts.Count) {throw ('Rollback HOLD on '+($conflicts -join ', '))}
 throw $failure
}
