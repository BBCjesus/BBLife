param([Parameter(Mandatory=$true)][string]$Database)
$ErrorActionPreference = 'Stop'
try {
    Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Security/Microsoft.PowerShell.Security.psd1') -ErrorAction Stop
    $current = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    $owner = (Get-Acl -LiteralPath $Database).GetOwner([System.Security.Principal.SecurityIdentifier])
    if ($current.User.Value -ne $owner.Value) { exit 1 }
    if (-not (Test-Path -LiteralPath $Database -PathType Leaf)) { exit 1 }
    exit 0
} catch { exit 1 }
