$privateRoot = Join-Path $PSScriptRoot 'private-runtime'
if (Test-Path -LiteralPath $privateRoot) { throw 'Fresh private runtime required' }
New-Item -ItemType Directory -Path $privateRoot | Out-Null
$ownerSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = New-Object Security.AccessControl.DirectorySecurity
$acl.SetOwner($ownerSid)
$acl.SetAccessRuleProtection($true, $false)
$inherit = [Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
foreach ($principal in @($ownerSid, [Security.Principal.SecurityIdentifier]'S-1-5-18')) {
  $rule = New-Object Security.AccessControl.FileSystemAccessRule($principal, 'FullControl', $inherit, 'None', 'Allow')
  $acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $privateRoot -AclObject $acl
$actual = Get-Acl -LiteralPath $privateRoot
if (-not $actual.AreAccessRulesProtected -or $actual.Access.Count -ne 2) { throw 'Private runtime ACL proof failed' }
Write-Output 'OWNER_SYSTEM_PRIVATE_RUNTIME_READY'
