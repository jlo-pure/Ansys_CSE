param(
  [string[]]$TrustedHosts = @("cfd_desktop", "CFD_Desktop.local")
)

$ErrorActionPreference = "Stop"

function Assert-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = [Security.Principal.WindowsPrincipal]::new($id)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from an elevated PowerShell window."
  }
}

Assert-Admin

Set-Service WinRM -StartupType Automatic
Start-Service WinRM

$existing = ""
try {
  $existing = (Get-Item WSMan:\localhost\Client\TrustedHosts).Value
}
catch {
  $existing = ""
}

$merged = New-Object System.Collections.Generic.List[string]
foreach ($item in ($existing -split ",")) {
  $trim = $item.Trim()
  if ($trim) { [void]$merged.Add($trim) }
}
foreach ($hostName in $TrustedHosts) {
  if ($hostName -and -not $merged.Contains($hostName)) {
    [void]$merged.Add($hostName)
  }
}

Set-Item WSMan:\localhost\Client\TrustedHosts -Value ($merged -join ",") -Force

Write-Host "Local WinRM client ready."
Write-Host "WinRM service:"
Get-Service WinRM | Select-Object Name,Status,StartType | Format-Table -AutoSize
Write-Host "TrustedHosts:"
Get-Item WSMan:\localhost\Client\TrustedHosts
