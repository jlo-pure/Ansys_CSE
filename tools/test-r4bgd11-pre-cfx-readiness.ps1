param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$LocalBgd = (Join-Path (Split-Path -Parent $PSScriptRoot) "visuals\bladegen_r4bgd11_000_promotion_20260520_002\R4BGD11_000_Blade.bgd"),
  [double]$MaxTeSpanMm = 10.0,
  [double]$MaxFlowpathRadiusMm = 45.0,
  [int]$ElementsPerCore = 60000,
  [int]$MinCores = 1,
  [int]$MaxCores = 12,
  [int]$ElementCount = 0,
  [switch]$VisualConfirmed,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function Get-CfdRecommendedCoreCount {
  param(
    [int]$ElementCount,
    [int]$ElementsPerCore,
    [int]$MinCores,
    [int]$MaxCores
  )
  if ($ElementCount -le 0) { return $null }
  if ($ElementsPerCore -le 0) { throw "ElementsPerCore must be positive." }
  $cores = [math]::Floor($ElementCount / $ElementsPerCore)
  if ($cores -lt $MinCores) { $cores = $MinCores }
  if ($cores -gt $MaxCores) { $cores = $MaxCores }
  return [int]$cores
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$bgdAuditScript = Join-Path $PSScriptRoot "audit-bladegen-bgd.py"
if (-not (Test-Path -LiteralPath $bgdAuditScript)) { throw "BGD audit script not found: $bgdAuditScript" }
if (-not (Test-Path -LiteralPath $LocalBgd)) { throw "Local BGD file not found: $LocalBgd" }

$tmpJson = Join-Path ([IO.Path]::GetTempPath()) ("r4bgd11-bgd-audit-" + [guid]::NewGuid().ToString("N") + ".json")
try {
  & python $bgdAuditScript $LocalBgd --max-te-span-mm $MaxTeSpanMm --max-flowpath-radius-mm $MaxFlowpathRadiusMm --json-out $tmpJson | Out-Null
  $bgdExit = $LASTEXITCODE
  $bgdRows = @(Get-Content -Raw -LiteralPath $tmpJson | ConvertFrom-Json)
}
finally {
  Remove-Item -LiteralPath $tmpJson -Force -ErrorAction SilentlyContinue
}
if ($bgdRows.Count -lt 1) { throw "BGD audit produced no rows." }
$bgdGate = $bgdRows[0]

$artifacts = @(
  [ordered]@{ Name = "blade_bgd"; RelativePath = "dp0\BG\TS\Blade.bgd"; Required = $true },
  [ordered]@{ Name = "geometry_agdb"; RelativePath = "dp0\Geom\DM\Geom.agdb"; Required = $true },
  [ordered]@{ Name = "mesh_geometry_agdb"; RelativePath = "dp0\SYS\DM\SYS.agdb"; Required = $true },
  [ordered]@{ Name = "mesh_database"; RelativePath = "dp0\global\MECH\SYS.mshdb"; Required = $true },
  [ordered]@{ Name = "mesh_export_pmdb"; RelativePath = "user_files\r4bgd11_000_mesh_export_probe\mechDat.pmdb"; Required = $true },
  [ordered]@{ Name = "mesh_export_acmo"; RelativePath = "user_files\r4bgd11_000_mesh_export_probe\mechDat.acmo"; Required = $true },
  [ordered]@{ Name = "mesh_export_asm"; RelativePath = "user_files\r4bgd11_000_mesh_export_probe\r4bgd11_000_mesh_export_asm.py"; Required = $true }
)

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  projectPath = [string]$project.projectPath
  filesPath = [string]$project.filesPath
  artifacts = $artifacts
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
function Test-RemotePath {
  param(
    [string]`$Name,
    [string]`$Path,
    [bool]`$Required
  )
  `$exists = Test-Path -LiteralPath `$Path
  `$item = if (`$exists) { Get-Item -LiteralPath `$Path } else { `$null }
  [pscustomobject]@{
    Name = `$Name
    Path = `$Path
    Required = `$Required
    Exists = `$exists
    Type = if (`$item) { if (`$item.PSIsContainer) { 'directory' } else { 'file' } } else { 'missing' }
    SizeMB = if (`$item -and -not `$item.PSIsContainer) { [math]::Round(`$item.Length / 1MB, 3) } else { `$null }
    LastWriteTime = if (`$item) { `$item.LastWriteTime } else { `$null }
  }
}
`$rows = @()
`$rows += Test-RemotePath -Name 'project_wbpj' -Path ([string]`$p.projectPath) -Required `$true
`$rows += Test-RemotePath -Name 'files_root' -Path ([string]`$p.filesPath) -Required `$true
foreach (`$artifact in @(`$p.artifacts)) {
  `$rows += Test-RemotePath -Name ([string]`$artifact.Name) -Path (Join-Path ([string]`$p.filesPath) ([string]`$artifact.RelativePath)) -Required ([bool]`$artifact.Required)
}
`$rows | ConvertTo-Json -Depth 6
"@

$remoteCheckDir = Join-Path $config.remoteRunRoot ("r4bgd11_pre_cfx_check_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
try {
  $remoteJson = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteCheckDir
}
finally {
  if ($remoteCheckDir -like "*\r4bgd11_pre_cfx_check_*") {
    Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "Remove-Item -LiteralPath '$remoteCheckDir' -Recurse -Force -ErrorAction SilentlyContinue" | Out-Null
  }
}
$remoteArtifacts = @($remoteJson | ConvertFrom-Json)
$missingRequired = @($remoteArtifacts | Where-Object { [bool]$_.Required -and -not [bool]$_.Exists })

$recommendedCores = Get-CfdRecommendedCoreCount -ElementCount $ElementCount -ElementsPerCore $ElementsPerCore -MinCores $MinCores -MaxCores $MaxCores
$bgdPass = [bool]$bgdGate.pass_bgd_gate
$artifactPass = $missingRequired.Count -eq 0
$readyForVisual = $bgdPass -and $artifactPass
$readyForCfxKeDiagnostic = $readyForVisual -and [bool]$VisualConfirmed

$reasonParts = New-Object System.Collections.Generic.List[string]
if (-not $bgdPass) { $reasonParts.Add("BGD gate failed.") }
if (-not $artifactPass) { $reasonParts.Add(("Missing required artifact(s): {0}" -f (($missingRequired | ForEach-Object { $_.Name }) -join ", "))) }
if ($readyForVisual -and -not $VisualConfirmed) { $reasonParts.Add("Ready for DesignModeler/BladeEditor visual inspection; CFX remains blocked until -VisualConfirmed is supplied after inspection.") }
if ($readyForCfxKeDiagnostic) { $reasonParts.Add("Visual confirmation supplied; ready to prepare a guarded k-epsilon diagnostic setup, not a production validation.") }
if ($reasonParts.Count -eq 0) { $reasonParts.Add("No status reason generated.") }

$status = [pscustomobject]@{
  ProjectKey = $ProjectKey
  LocalBgd = (Resolve-Path -LiteralPath $LocalBgd).Path
  BgdGatePassed = $bgdPass
  RequiredArtifactsPresent = $artifactPass
  ReadyForVisualInspection = $readyForVisual
  VisualConfirmed = [bool]$VisualConfirmed
  ReadyForCfxKeDiagnostic = $readyForCfxKeDiagnostic
  ElementCount = if ($ElementCount -gt 0) { $ElementCount } else { $null }
  ElementsPerCore = $ElementsPerCore
  MinCores = $MinCores
  MaxCores = $MaxCores
  RecommendedCores = $recommendedCores
  KEpsilonYPlusPreferred = "50-100"
  KEpsilonYPlusScreening = "30-150"
  Reason = ($reasonParts -join " ")
  BgdGate = $bgdGate
  RemoteArtifacts = $remoteArtifacts
}

if ($PassThru) { return $status }

$status |
  Select-Object ProjectKey,BgdGatePassed,RequiredArtifactsPresent,ReadyForVisualInspection,VisualConfirmed,ReadyForCfxKeDiagnostic,ElementCount,RecommendedCores,Reason |
  Format-List

$remoteArtifacts | Format-Table Name,Required,Exists,SizeMB,LastWriteTime,Path -AutoSize

if (-not $readyForVisual) { exit 1 }
exit 0
