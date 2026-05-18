param(
  [string]$PublicKeyPath = "",
  [switch]$AlsoAuthorizeAdministrators = $true
)

$ErrorActionPreference = "Stop"

function Test-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = [Security.Principal.WindowsPrincipal]::new($id)
  return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Add-KeyLine {
  param(
    [string]$AuthorizedKeysPath,
    [string]$KeyLine
  )

  $dir = Split-Path -Parent $AuthorizedKeysPath
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  if (-not (Test-Path -LiteralPath $AuthorizedKeysPath)) {
    New-Item -ItemType File -Path $AuthorizedKeysPath -Force | Out-Null
  }

  $existing = Get-Content -LiteralPath $AuthorizedKeysPath -ErrorAction SilentlyContinue
  if ($existing -notcontains $KeyLine) {
    Add-Content -LiteralPath $AuthorizedKeysPath -Value $KeyLine -Encoding ASCII
    Write-Host "Added key to $AuthorizedKeysPath"
  }
  else {
    Write-Host "Key already present in $AuthorizedKeysPath"
  }
}

function Lock-UserAuthorizedKeysAcl {
  param([string]$Path)
  $user = "$env:USERDOMAIN\$env:USERNAME"
  & icacls $Path /inheritance:r | Out-Host
  & icacls $Path /grant:r "$user:F" "SYSTEM:F" | Out-Host
}

function Lock-AdminAuthorizedKeysAcl {
  param([string]$Path)
  & icacls $Path /inheritance:r | Out-Host
  & icacls $Path /grant:r "Administrators:F" "SYSTEM:F" | Out-Host
}

if (-not $PublicKeyPath) {
  $PublicKeyPath = Join-Path $PSScriptRoot "codex_id_ed25519.pub"
}
if (-not (Test-Path -LiteralPath $PublicKeyPath)) {
  throw "Public key file not found: $PublicKeyPath"
}

$keyLine = (Get-Content -LiteralPath $PublicKeyPath -Raw).Trim()
if ($keyLine -notmatch '^ssh-ed25519\s+') {
  throw "Unexpected public key format in $PublicKeyPath"
}

Write-Host "Computer: $env:COMPUTERNAME"
Write-Host "User: $env:USERDOMAIN\$env:USERNAME"

$userAuth = Join-Path $env:USERPROFILE ".ssh\authorized_keys"
Add-KeyLine -AuthorizedKeysPath $userAuth -KeyLine $keyLine
Lock-UserAuthorizedKeysAcl -Path $userAuth

$isAdmin = Test-Admin
if ($AlsoAuthorizeAdministrators -and $isAdmin) {
  $adminAuth = "C:\ProgramData\ssh\administrators_authorized_keys"
  Add-KeyLine -AuthorizedKeysPath $adminAuth -KeyLine $keyLine
  Lock-AdminAuthorizedKeysAcl -Path $adminAuth
}
elseif ($AlsoAuthorizeAdministrators) {
  Write-Host "Not elevated; skipped C:\ProgramData\ssh\administrators_authorized_keys"
}

Write-Host "Ensuring sshd is running and enabled."
Set-Service sshd -StartupType Automatic -ErrorAction SilentlyContinue
Start-Service sshd -ErrorAction SilentlyContinue

Write-Host "OpenSSH key authorization complete."
