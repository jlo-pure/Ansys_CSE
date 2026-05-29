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

function Get-OpenPropOperatingPoint {
  param(
    [string]$OperatingPoint = "",
    [string]$ConfigPath = (Join-Path (Get-CfdRepoRoot) "config\openprop-operating-points.json")
  )
  if (-not (Test-Path -LiteralPath $ConfigPath)) {
    throw "OpenProp operating-point config file not found: $ConfigPath"
  }
  $config = Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json
  $name = $OperatingPoint
  if ([string]::IsNullOrWhiteSpace($name)) {
    $name = [string]$config.default
  }
  if ([string]::IsNullOrWhiteSpace($name)) {
    throw "OpenProp operating-point config has no default operating point."
  }
  $points = $config.operatingPoints
  if ($null -eq $points -or -not ($points.PSObject.Properties.Name -contains $name)) {
    $available = if ($points) { ($points.PSObject.Properties.Name -join ", ") } else { "" }
    throw "Unknown OpenProp operating point '$name'. Available: $available"
  }
  $point = $points.$name
  $point | Add-Member -NotePropertyName Name -NotePropertyValue $name -Force
  return $point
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
  $remoteCommand = "powershell.exe -NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded"
  $output = & ssh $SshHost $remoteCommand
  if ($LASTEXITCODE -ne 0) {
    throw "Remote PowerShell command failed on $SshHost with exit code $LASTEXITCODE"
  }
  return $output
}

function Invoke-CfdRemotePowerShellFile {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$Script,
    [Parameter(Mandatory=$true)][string]$RemoteDirectory,
    [string]$ScriptName = "codex_remote.ps1"
  )
  $localTempDir = Join-Path ([IO.Path]::GetTempPath()) ("codex-remote-" + [guid]::NewGuid().ToString("N"))
  $localScript = Join-Path $localTempDir $ScriptName
  $wrapped = @"
`$ProgressPreference = 'SilentlyContinue'
`$ErrorActionPreference = 'Stop'
$Script
"@
  try {
    New-Item -ItemType Directory -Force -Path $localTempDir | Out-Null
    Set-Content -LiteralPath $localScript -Value $wrapped -Encoding UTF8
    Invoke-CfdRemotePowerShell -SshHost $SshHost -Script "New-Item -ItemType Directory -Force -Path '$RemoteDirectory' | Out-Null" | Out-Null
    Copy-CfdToRemote -SshHost $SshHost -LocalPath $localScript -RemoteDirectory $RemoteDirectory
    $remoteScript = Join-Path $RemoteDirectory $ScriptName
    return Invoke-CfdRemotePowerShell -SshHost $SshHost -Script "& '$remoteScript'"
  }
  finally {
    Remove-Item -LiteralPath $localTempDir -Recurse -Force -ErrorAction SilentlyContinue
  }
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
  & scp $remote $LocalPath
  if ($LASTEXITCODE -ne 0 -and -not $Optional) {
    throw "scp download failed for $RemotePath"
  }
}

function ConvertTo-CfdBase64Json {
  param([Parameter(Mandatory=$true)]$Object)
  $json = $Object | ConvertTo-Json -Depth 30 -Compress
  return [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
}

function ConvertFrom-CfdJsonArray {
  param([Parameter(Mandatory=$true)][AllowEmptyString()][string]$Json)
  if ([string]::IsNullOrWhiteSpace($Json)) { return @() }
  $parsed = $Json | ConvertFrom-Json
  if ($null -eq $parsed) { return @() }
  if ($parsed -is [array]) { return @($parsed) }
  if (
    $parsed.PSObject.Properties.Name -contains "value" -and
    $parsed.PSObject.Properties.Name -contains "Count" -and
    $parsed.value -is [array]
  ) {
    return @($parsed.value)
  }
  return @($parsed)
}

function Get-CfdRecommendedCoreCount {
  param(
    [Parameter(Mandatory=$true)][int]$ElementCount,
    [int]$ElementsPerCore = 60000,
    [int]$MinCores = 1,
    [int]$MaxCores = 12
  )
  if ($ElementCount -le 0) { throw "ElementCount must be positive." }
  if ($ElementsPerCore -le 0) { throw "ElementsPerCore must be positive." }
  if ($MinCores -lt 1) { throw "MinCores must be at least 1." }
  if ($MaxCores -lt $MinCores) { throw "MaxCores must be greater than or equal to MinCores." }
  $cores = [math]::Floor($ElementCount / $ElementsPerCore)
  if ($cores -lt $MinCores) { $cores = $MinCores }
  if ($cores -gt $MaxCores) { $cores = $MaxCores }
  return [int]$cores
}
