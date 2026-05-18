$ErrorActionPreference = "Stop"

function Get-CfdRepoRoot {
  return (Split-Path -Parent $PSScriptRoot)
}

function Get-CfdPipelineConfig {
  param(
    [string]$ConfigPath = (Join-Path (Get-CfdRepoRoot) "config\cfd-pipeline.json")
  )
  if (-not (Test-Path -LiteralPath $ConfigPath)) {
    throw "Config file not found: $ConfigPath"
  }
  return (Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json)
}

function ConvertTo-CfdSftpPath {
  param([Parameter(Mandatory=$true)][string]$WindowsPath)
  return ($WindowsPath -replace "\\", "/")
}

function Invoke-CfdRemotePowerShell {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$Script
  )
  $wrapped = @"
`$ProgressPreference = 'SilentlyContinue'
`$ErrorActionPreference = 'Stop'
$Script
"@
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($wrapped))
  $output = & ssh $SshHost powershell.exe -NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded
  if ($LASTEXITCODE -ne 0) {
    throw "Remote PowerShell command failed on $SshHost with exit code $LASTEXITCODE"
  }
  return $output
}

function Copy-CfdToRemote {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$LocalPath,
    [Parameter(Mandatory=$true)][string]$RemoteDirectory
  )
  if (-not (Test-Path -LiteralPath $LocalPath)) {
    throw "Local file not found: $LocalPath"
  }
  $remote = "{0}:{1}/" -f $SshHost, (ConvertTo-CfdSftpPath $RemoteDirectory)
  & scp $LocalPath $remote
  if ($LASTEXITCODE -ne 0) {
    throw "scp upload failed for $LocalPath"
  }
}

function Copy-CfdFromRemote {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$RemotePath,
    [Parameter(Mandatory=$true)][string]$LocalPath,
    [switch]$Optional
  )
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LocalPath) | Out-Null
  $remote = "{0}:{1}" -f $SshHost, (ConvertTo-CfdSftpPath $RemotePath)
  if ($Optional) {
    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
      & scp $remote $LocalPath 2>$null | Out-Null
      if ($LASTEXITCODE -ne 0) { return }
    }
    finally {
      $ErrorActionPreference = $oldPreference
    }
  }
  else {
    & scp $remote $LocalPath
  }
  if ($LASTEXITCODE -ne 0 -and -not $Optional) {
    throw "scp download failed for $RemotePath"
  }
}

function ConvertTo-CfdBase64Json {
  param([Parameter(Mandatory=$true)]$Object)
  $json = $Object | ConvertTo-Json -Depth 30 -Compress
  return [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
}

function Invoke-CfdRemotePowerShellFile {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$Script,
    [Parameter(Mandatory=$true)][string]$RemoteDirectory,
    [string]$ScriptName = "codex-remote.ps1"
  )
  Invoke-CfdRemotePowerShell -SshHost $SshHost -Script "New-Item -ItemType Directory -Force -Path '$RemoteDirectory' | Out-Null" | Out-Null
  $localScript = Join-Path ([IO.Path]::GetTempPath()) ("codex-" + [guid]::NewGuid().ToString("N") + ".ps1")
  try {
    $wrapped = @"
`$ProgressPreference = 'SilentlyContinue'
`$ErrorActionPreference = 'Stop'
$Script
"@
    $wrapped | Set-Content -LiteralPath $localScript -Encoding ASCII
    Copy-CfdToRemote -SshHost $SshHost -LocalPath $localScript -RemoteDirectory $RemoteDirectory
    $remoteScript = Join-Path $RemoteDirectory (Split-Path -Leaf $localScript)
    return Invoke-CfdRemotePowerShell -SshHost $SshHost -Script "& '$remoteScript'"
  }
  finally {
    Remove-Item -LiteralPath $localScript -Force -ErrorAction SilentlyContinue
  }
}
