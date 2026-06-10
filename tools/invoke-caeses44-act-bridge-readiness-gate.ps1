param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$CurrentBridgePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj",
  [string]$CaesesWbAppPath = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_WB_App.wbex",
  [string]$CaesesTurboGridAppPath = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_TurboGrid_Engine.wbex",
  [string]$TransferXmlPath = "C:\Program Files\ANSYS Inc\v252\Addins\ACT\bin\Win64\TransferTypeDirectPropertyAccessList.xml",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if (-not $RunId) {
  $RunId = "caeses44_act_bridge_readiness_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_act_bridge_readiness"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  currentBridgePath = $CurrentBridgePath
  caesesWbAppPath = $CaesesWbAppPath
  caesesTurboGridAppPath = $CaesesTurboGridAppPath
  transferXmlPath = $TransferXmlPath
  remoteRunDir = $remoteRunDir
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null

function Get-PathEvidence {
  param(
    [Parameter(Mandatory = `$true)][string]`$Name,
    [Parameter(Mandatory = `$true)][string]`$Role,
    [Parameter(Mandatory = `$true)][string]`$Path,
    [Parameter(Mandatory = `$true)][bool]`$Required
  )
  `$exists = Test-Path -LiteralPath `$Path
  `$item = if (`$exists) { Get-Item -LiteralPath `$Path } else { `$null }
  return [ordered]@{
    name = `$Name
    role = `$Role
    path = `$Path
    required = `$Required
    exists = `$exists
    bytes = if (`$item) { [int64]`$item.Length } else { 0 }
    lastWriteTimeUtc = if (`$item) { `$item.LastWriteTimeUtc.ToString('s') } else { '' }
  }
}

`$paths = @(
  (Get-PathEvidence -Name 'caeses_wb_app' -Role 'primary_installed_extension' -Path ([string]`$p.caesesWbAppPath) -Required `$true),
  (Get-PathEvidence -Name 'caeses_turbogrid_app' -Role 'available_secondary_extension' -Path ([string]`$p.caesesTurboGridAppPath) -Required `$false),
  (Get-PathEvidence -Name 'transfer_type_direct_property_xml' -Role 'workbench_direct_transfer_type_config' -Path ([string]`$p.transferXmlPath) -Required `$true),
  (Get-PathEvidence -Name 'current_native_act_bridge' -Role 'current_workbench_bridge_project' -Path ([string]`$p.currentBridgePath) -Required `$true),
  (Get-PathEvidence -Name 'source_propeller_fdb' -Role 'current_caeses_source_file' -Path ([string]`$p.propFdbRemotePath) -Required `$true)
)

`$transferText = if (Test-Path -LiteralPath ([string]`$p.transferXmlPath)) { [string](Get-Content -Raw -LiteralPath ([string]`$p.transferXmlPath)) } else { '' }
`$transferHasFemSetup = `$transferText -match 'FEMSetup'
`$transferHasTurboGeometry = `$transferText -match 'TurboGeometry'

`$caesesProcesses = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { `$_.ProcessName -like 'CAESES*' } | Select-Object ProcessName,Id,MainWindowTitle)
`$workbenchProcesses = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { `$_.ProcessName -in @('RunWB2','AnsysWBU','AnsysFW','AnsysFWW') } | Select-Object ProcessName,Id,MainWindowTitle)
`$missingRequired = @(`$paths | Where-Object { [bool]`$_.required -and -not [bool]`$_.exists })

`$status = if (`$missingRequired.Count -gt 0) {
  'ACT_BRIDGE_BLOCKED_MISSING_REQUIRED_FILE'
} elseif (-not `$transferHasFemSetup) {
  'ACT_BRIDGE_BLOCKED_TRANSFER_TYPE_CONFIG'
} else {
  'ACT_BRIDGE_READY_GEARCASE_BLOCKED'
}

`$summary = [ordered]@{
  generatedAtRemote = (Get-Date).ToString('s')
  status = `$status
  remoteRunDir = `$p.remoteRunDir
  pathEvidence = `$paths
  transferXml = [ordered]@{
    path = [string]`$p.transferXmlPath
    hasFemSetup = [bool]`$transferHasFemSetup
    hasTurboGeometry = [bool]`$transferHasTurboGeometry
  }
  processEvidence = [ordered]@{
    caesesProcessCount = @(`$caesesProcesses).Count
    workbenchProcessCount = @(`$workbenchProcesses).Count
    caesesProcesses = `$caesesProcesses
    workbenchProcesses = `$workbenchProcesses
  }
  installedExtensionDecision = 'Use the installed CAESES Workbench ACT app as the primary bridge. Keep custom ACT fallback thin and only use it if the installed app cannot expose parameters or refresh geometry.'
  geometryHandoffDecision = 'Workbench ACT should use SAT export scopes and CAESES color/name identifiers. STEP remains the direct PyFluent diagnostic path.'
  gearcaseStatus = 'BLOCKED_UNTIL_DEDICATED_STATIONARY_GEARCASE_FINAL_EXPORT_PASSES_OBJECT_PATH_PROBE'
  doeStatus = 'BLOCKED_UNTIL_GEARCASE_DOMAIN_MESH_MRF_AND_VALIDATION_GATES_PASS'
}
`$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'act_bridge_readiness_summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_act_bridge_readiness.ps1" | Out-Null

$summaryPath = Join-Path $localRunDir "act_bridge_readiness_summary.json"
$csvPath = Join-Path $localRunDir "act_bridge_readiness_summary.csv"
Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "act_bridge_readiness_summary.json") -LocalPath $summaryPath

$summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
$rows = [System.Collections.Generic.List[object]]::new()
$rows.Add([pscustomobject]@{ type = "status"; name = "act_bridge"; status = [string]$summary.status; value = [string]$summary.remoteRunDir }) | Out-Null
foreach ($item in @($summary.pathEvidence)) {
  $rows.Add([pscustomobject]@{
    type = "path"
    name = [string]$item.name
    status = if ([bool]$item.exists) { "present" } elseif ([bool]$item.required) { "missing_required" } else { "missing_optional" }
    value = [string]$item.path
  }) | Out-Null
}
$rows.Add([pscustomobject]@{ type = "transfer_xml"; name = "FEMSetup"; status = if ([bool]$summary.transferXml.hasFemSetup) { "present" } else { "missing" }; value = [string]$summary.transferXml.path }) | Out-Null
$rows.Add([pscustomobject]@{ type = "transfer_xml"; name = "TurboGeometry"; status = if ([bool]$summary.transferXml.hasTurboGeometry) { "present" } else { "missing" }; value = [string]$summary.transferXml.path }) | Out-Null
$rows.Add([pscustomobject]@{ type = "process"; name = "CAESES"; status = if ([int]$summary.processEvidence.caesesProcessCount -eq 0) { "none" } else { "open" }; value = [string]$summary.processEvidence.caesesProcessCount }) | Out-Null
$rows.Add([pscustomobject]@{ type = "process"; name = "Workbench"; status = if ([int]$summary.processEvidence.workbenchProcessCount -eq 0) { "none" } else { "open" }; value = [string]$summary.processEvidence.workbenchProcessCount }) | Out-Null
$rows.Add([pscustomobject]@{ type = "gate"; name = "gearcase"; status = "blocked"; value = [string]$summary.gearcaseStatus }) | Out-Null
$rows.Add([pscustomobject]@{ type = "gate"; name = "doe_rso"; status = "blocked"; value = [string]$summary.doeStatus }) | Out-Null
$rows | Export-Csv -LiteralPath $csvPath -NoTypeInformation

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    SummaryPath = $summaryPath
    CsvPath = $csvPath
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
Write-Host "Summary: $summaryPath"
Write-Host "CSV: $csvPath"
$summary | Format-List
