param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$NdfFileName = "op_0057_Ansys.ndf",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 600,
  [switch]$TryWriteNdf,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

if (-not $RunId) {
  $candidateLeaf = Split-Path -Leaf $CandidateRemoteDir
  $RunId = "openprop_ndf_geometry_${candidateLeaf}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$script = Join-Path $PSScriptRoot "invoke-openprop-step-geometry-smoke.ps1"
$args = @{
  CandidateRemoteDir = $CandidateRemoteDir
  StepFileName = $NdfFileName
  ConfigPath = $ConfigPath
  OutputRoot = $OutputRoot
  RunId = $RunId
  TimeoutSec = $TimeoutSec
}
if ($TryWriteNdf) { $args.TryWriteNdf = $true }
if ($PassThru) { $args.PassThru = $true }

& $script @args
