param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\OPENPROP_ANSYS_READINESS_latest.json"),
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$remoteRunDir = Join-Path $config.remoteRunRoot "openprop_readiness"

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$toolPaths = [ordered]@{
  Workbench = [string]$config.runWb2Exe
  CFDPost = [string]$config.cfdPostExe
  CFXPre = (Join-Path $versionRoot "CFX\bin\cfx5pre.exe")
  CFXSolve = (Join-Path $versionRoot "CFX\bin\cfx5solve.exe")
  TurboGrid = (Join-Path $versionRoot "TurboGrid\bin\cfxtg.exe")
  Fluent = (Join-Path $versionRoot "fluent\ntbin\win64\fluent.exe")
  SpaceClaim = (Join-Path $versionRoot "scdm\SpaceClaim.exe")
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  remoteRunRoot = [string]$config.remoteRunRoot
  ansysProjectsRoot = [string]$config.ansysProjectsRoot
  tools = $toolPaths
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
function Test-OpenPropPath {
  param(
    [string]`$Name,
    [string]`$Path
  )
  `$exists = Test-Path -LiteralPath `$Path
  `$item = if (`$exists) { Get-Item -LiteralPath `$Path } else { `$null }
  [pscustomobject]@{
    Name = `$Name
    Path = `$Path
    Exists = `$exists
    Type = if (`$item -and `$item.PSIsContainer) { "directory" } elseif (`$item) { "file" } else { "missing" }
    Length = if (`$item -and -not `$item.PSIsContainer) { `$item.Length } else { `$null }
    LastWriteTime = if (`$item) { `$item.LastWriteTime } else { `$null }
  }
}

`$rows = @()
`$rows += Test-OpenPropPath -Name "remoteRunRoot" -Path ([string]`$payload.remoteRunRoot)
`$rows += Test-OpenPropPath -Name "ansysProjectsRoot" -Path ([string]`$payload.ansysProjectsRoot)
foreach (`$prop in `$payload.tools.PSObject.Properties) {
  `$rows += Test-OpenPropPath -Name ([string]`$prop.Name) -Path ([string]`$prop.Value)
}
`$summary = [pscustomobject]@{
  Timestamp = Get-Date -Format o
  ComputerName = `$env:COMPUTERNAME
  User = "`$env:USERDOMAIN\`$env:USERNAME"
  Rows = `$rows
  RequiredOk = -not @(`$rows | Where-Object { `$_.Name -in @("remoteRunRoot","ansysProjectsRoot","Workbench","CFXPre","CFXSolve","TurboGrid","CFDPost") -and -not `$_.Exists }).Count
}
`$summary | ConvertTo-Json -Depth 6
"@

$json = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "openprop_readiness.ps1"
$summary = $json | ConvertFrom-Json

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding ASCII

if ($PassThru) {
  return $summary
}

$summary.Rows | Sort-Object Name | Format-Table Name,Exists,Type,Length,Path -AutoSize
Write-Host "Readiness JSON: $OutputPath"
if (-not $summary.RequiredOk) {
  Write-Warning "One or more required OpenProp-to-Ansys paths are missing."
  exit 1
}
