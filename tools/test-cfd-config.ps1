param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfdPostExe = $config.cfdPostExe
  runWb2Exe = $config.runWb2Exe
  remoteRunRoot = $config.remoteRunRoot
  ansysProjectsRoot = $config.ansysProjectsRoot
  projects = @($config.projects)
  cfdpostCases = @($config.cfdpostCases)
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
function Test-CfdPath {
  param(
    [string]`$Scope,
    [string]`$Key,
    [string]`$Kind,
    [string]`$Path
  )
  if (-not `$Path) {
    return [pscustomobject]@{ Scope=`$Scope; Key=`$Key; Kind=`$Kind; Path=''; Exists=`$false; Type='missing'; SizeMB=`$null; LastWriteTime=`$null }
  }
  `$exists = Test-Path -LiteralPath `$Path
  `$type = 'missing'
  `$size = `$null
  `$write = `$null
  if (`$exists) {
    `$item = Get-Item -LiteralPath `$Path
    `$type = if (`$item.PSIsContainer) { 'directory' } else { 'file' }
    if (-not `$item.PSIsContainer) { `$size = [math]::Round(`$item.Length / 1MB, 2) }
    `$write = `$item.LastWriteTime
  }
  [pscustomobject]@{ Scope=`$Scope; Key=`$Key; Kind=`$Kind; Path=`$Path; Exists=`$exists; Type=`$type; SizeMB=`$size; LastWriteTime=`$write }
}

`$rows = @()
`$rows += Test-CfdPath -Scope 'tool' -Key 'cfdpost' -Kind 'exe' -Path ([string]`$payload.cfdPostExe)
`$rows += Test-CfdPath -Scope 'tool' -Key 'workbench' -Kind 'exe' -Path ([string]`$payload.runWb2Exe)
`$rows += Test-CfdPath -Scope 'root' -Key 'remoteRunRoot' -Kind 'directory' -Path ([string]`$payload.remoteRunRoot)
`$rows += Test-CfdPath -Scope 'root' -Key 'ansysProjectsRoot' -Kind 'directory' -Path ([string]`$payload.ansysProjectsRoot)
foreach (`$project in @(`$payload.projects)) {
  `$rows += Test-CfdPath -Scope 'project' -Key ([string]`$project.key) -Kind 'projectPath' -Path ([string]`$project.projectPath)
  `$rows += Test-CfdPath -Scope 'project' -Key ([string]`$project.key) -Kind 'filesPath' -Path ([string]`$project.filesPath)
  if (`$project.PSObject.Properties.Name -contains 'designPointLog') {
    `$designPointLog = [string]`$project.designPointLog
    if (-not [string]::IsNullOrWhiteSpace(`$designPointLog)) {
      `$rows += Test-CfdPath -Scope 'project' -Key ([string]`$project.key) -Kind 'designPointLog' -Path `$designPointLog
    }
  }
}
foreach (`$case in @(`$payload.cfdpostCases)) {
  `$rows += Test-CfdPath -Scope 'cfdpostCase' -Key ([string]`$case.key) -Kind 'result' -Path ([string]`$case.result)
  `$rows += Test-CfdPath -Scope 'cfdpostCase' -Key ([string]`$case.key) -Kind 'workDir' -Path ([string]`$case.workDir)
}
`$rows | ConvertTo-Json -Depth 5
"@

$remoteCheckDir = Join-Path $config.remoteRunRoot "cfd_config_check"
$json = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteCheckDir -ScriptName "test-cfd-config.ps1"
$rows = @($json | ConvertFrom-Json)

if ($PassThru) {
  return $rows
}

$rows |
  Sort-Object Scope,Key,Kind |
  Format-Table Scope,Key,Kind,Exists,Type,SizeMB,LastWriteTime,Path -AutoSize

$missing = @($rows | Where-Object { -not $_.Exists })
if ($missing.Count -gt 0) {
  Write-Warning ("Missing configured remote path(s): {0}" -f $missing.Count)
  exit 1
}
