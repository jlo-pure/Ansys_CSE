param(
  [switch]$EnableLocalAdminToken = $true,
  [switch]$SetActiveNetworksPrivate = $true,
  [string]$LogPath = ""
)

$ErrorActionPreference = "Stop"

function Assert-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = [Security.Principal.WindowsPrincipal]::new($id)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from an elevated PowerShell window on cfd_desktop."
  }
}

function Write-Step {
  param([string]$Message)
  $line = "[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $Message
  Write-Host $line
  if ($script:LogPath) {
    Add-Content -LiteralPath $script:LogPath -Value $line -Encoding ASCII
  }
}

Assert-Admin

if (-not $LogPath) {
  $LogPath = Join-Path $PSScriptRoot "enable_remote_access_log.txt"
}
$script:LogPath = $LogPath
Set-Content -LiteralPath $script:LogPath -Value ("Remote access enable log started {0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)) -Encoding ASCII

Write-Step "Computer: $env:COMPUTERNAME"
Write-Step "User: $env:USERDOMAIN\$env:USERNAME"

if ($SetActiveNetworksPrivate) {
  Write-Step "Setting active network profiles to Private."
  Get-NetConnectionProfile |
    Where-Object { $_.IPv4Connectivity -ne "Disconnected" -or $_.IPv6Connectivity -ne "Disconnected" } |
    ForEach-Object {
      Write-Step ("  {0}: {1} -> Private" -f $_.InterfaceAlias, $_.NetworkCategory)
      Set-NetConnectionProfile -InterfaceIndex $_.InterfaceIndex -NetworkCategory Private
    }
}

Write-Step "Enabling WinRM and PowerShell remoting."
Set-Service WinRM -StartupType Automatic
Start-Service WinRM
Enable-PSRemoting -Force -SkipNetworkProfileCheck
Enable-NetFirewallRule -DisplayGroup "Windows Remote Management" | Out-Null

Write-Step "Keeping WinRM hardened: Basic auth off, unencrypted traffic off."
Set-Item WSMan:\localhost\Service\Auth\Basic -Value $false
Set-Item WSMan:\localhost\Service\AllowUnencrypted -Value $false

Write-Step "Enabling SMB file sharing firewall group and admin shares."
Set-Service LanmanServer -StartupType Automatic
Start-Service LanmanServer
Enable-NetFirewallRule -DisplayGroup "File and Printer Sharing" | Out-Null
Enable-NetFirewallRule -DisplayGroup "Network Discovery" -ErrorAction SilentlyContinue | Out-Null
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters" `
  -Name AutoShareWks `
  -PropertyType DWord `
  -Value 1 `
  -Force | Out-Null

if ($EnableLocalAdminToken) {
  Write-Step "Enabling full remote token for local Administrators accounts for C$ access."
  New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" `
    -Name LocalAccountTokenFilterPolicy `
    -PropertyType DWord `
    -Value 1 `
    -Force | Out-Null
}
else {
  Write-Step "Skipped LocalAccountTokenFilterPolicy."
}

Write-Step "Restarting SMB server service so AutoShareWks is applied."
Restart-Service LanmanServer -Force

Write-Step "Current listeners:"
winrm enumerate winrm/config/listener | Out-String | ForEach-Object { $_.TrimEnd() } | Add-Content -LiteralPath $script:LogPath -Encoding ASCII
winrm enumerate winrm/config/listener

Write-Step "Shares:"
Get-SmbShare | Select-Object Name,Path,Description | Format-Table -AutoSize | Out-String | Add-Content -LiteralPath $script:LogPath -Encoding ASCII
Get-SmbShare | Select-Object Name,Path,Description | Format-Table -AutoSize

Write-Step "Done. From the other PC, test: Test-WSMan cfd_desktop and net use \\cfd_desktop\C$ /user:cfd_desktop\ADMINUSER"
