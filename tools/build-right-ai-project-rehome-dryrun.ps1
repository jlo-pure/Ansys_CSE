param(
    [string]$SourceRepo = "C:\AI_projects\Ansys_CSE",
    [string]$CompanionOpenProp = "C:\AI_projects\openprop",
    [string]$TargetRepo = "C:\AI_projects\ansys-prop-cfd",
    [string]$ArtifactRoot = "C:\AI_artifacts\ansys-prop-cfd",
    [string]$ReferenceRoot = "C:\AI_reference\ansys",
    [switch]$AsJson
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-PathSummary {
    param([Parameter(Mandatory=$true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return [pscustomobject]@{
            path = $Path
            exists = $false
            fileCount = 0
            sizeMB = 0.0
        }
    }

    $files = Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction SilentlyContinue
    $measure = $files | Measure-Object Length -Sum
    return [pscustomobject]@{
        path = $Path
        exists = $true
        fileCount = @($files).Count
        sizeMB = [math]::Round((($measure.Sum | ForEach-Object { if ($_ -eq $null) { 0 } else { $_ } }) / 1MB), 2)
    }
}

$sourceKeep = @(
    "tools",
    "config",
    "plans",
    "CSE_files",
    "AGENTS.md",
    "README.md",
    ".gitignore"
)

$artifactMove = @(
    "pyfluent_mrf_runs",
    "pyfluent_step_runs",
    "pyfluent_postprocess_runs",
    "pyfluent_mesh_check_runs",
    "pyfluent_wall_split_probe",
    "workbench_runs",
    "caeses_runs",
    "openwater_domain_runs",
    "turbogrid_mesh_runs",
    "turbogrid_ndf_runs",
    "cfx_build_runs",
    "cfx_solve_runs",
    "local_runs",
    "remote_runs",
    "backup",
    "scratch",
    "review_projects",
    "visuals"
)

$referenceMove = @(
    "resources"
)

$candidateGitIgnore = @(
    "",
    "# Heavy binary solver outputs",
    "*.cas.h5",
    "*.dat.h5",
    "*.msh.h5",
    "*.agdb",
    "*.pmdb",
    "*.mechdb",
    "",
    "# Local generated probes/artifacts",
    "pyfluent_wall_split_probe/",
    "pyfluent_postprocess_runs/",
    "visuals/",
    "resources/",
    "",
    "# Local machine logs",
    "*.log"
)

$plan = [pscustomobject]@{
    dryRunOnly = $true
    sourceRepo = $SourceRepo
    companionOpenProp = $CompanionOpenProp
    targetRepo = $TargetRepo
    artifactRoot = $ArtifactRoot
    referenceRoot = $ReferenceRoot
    sourceKeep = $sourceKeep
    artifactMove = $artifactMove
    referenceMove = $referenceMove
    sourceRepoSummary = Get-PathSummary -Path $SourceRepo
    companionOpenPropSummary = Get-PathSummary -Path $CompanionOpenProp
    targetExists = Test-Path -LiteralPath $TargetRepo
    artifactRootExists = Test-Path -LiteralPath $ArtifactRoot
    referenceRootExists = Test-Path -LiteralPath $ReferenceRoot
    candidateGitIgnoreAppend = $candidateGitIgnore
    notes = @(
        "No files are moved by this script.",
        "Close CAESES, Workbench, Fluent, and editors before an actual copy/move.",
        "Keep the left CFD PC offline and do not reboot it.",
        "Use copy-first migration, validate, then archive the old folder."
    )
}

if ($AsJson) {
    $plan | ConvertTo-Json -Depth 5
    return
}

Write-Host "DRY RUN ONLY - no files will be moved." -ForegroundColor Yellow
Write-Host ""
Write-Host "Source repo:       $SourceRepo"
Write-Host "Companion folder:  $CompanionOpenProp"
Write-Host "Target repo:       $TargetRepo"
Write-Host "Artifact root:     $ArtifactRoot"
Write-Host "Reference root:    $ReferenceRoot"
Write-Host ""
Write-Host "Keep in Git repo:"
$sourceKeep | ForEach-Object { Write-Host "  - $_" }
Write-Host ""
Write-Host "Move outside Git as artifacts:"
$artifactMove | ForEach-Object { Write-Host "  - $_" }
Write-Host ""
Write-Host "Move outside Git as reference:"
$referenceMove | ForEach-Object { Write-Host "  - $_" }
Write-Host ""
Write-Host "Candidate .gitignore additions:"
$candidateGitIgnore | ForEach-Object { Write-Host $_ }
Write-Host ""
Write-Host "Run with -AsJson for machine-readable output."
