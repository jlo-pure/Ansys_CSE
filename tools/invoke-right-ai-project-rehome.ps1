param(
    [string]$SourceRepo = "C:\AI_projects\Ansys_CSE",
    [string]$CompanionOpenProp = "C:\AI_projects\openprop",
    [string]$TargetRepo = "C:\AI_projects\ansys-prop-cfd",
    [string]$ArtifactRoot = "C:\AI_artifacts\ansys-prop-cfd",
    [string]$ReferenceRoot = "C:\AI_reference\ansys",
    [switch]$CopyArtifacts,
    [switch]$CopyReferenceLibrary,
    [switch]$CopyOpenPropSource,
    [switch]$SkipGitInit,
    [switch]$AllowExistingTarget,
    [switch]$StageInitial,
    [switch]$Execute,
    [switch]$AsJson
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Convert-ToFullPath {
    param([Parameter(Mandatory=$true)][string]$Path)
    return [System.IO.Path]::GetFullPath($Path)
}

function Test-IsSubPath {
    param(
        [Parameter(Mandatory=$true)][string]$Child,
        [Parameter(Mandatory=$true)][string]$Parent
    )

    $childFull = Convert-ToFullPath -Path $Child
    $parentFull = Convert-ToFullPath -Path $Parent
    if (-not $parentFull.EndsWith("\")) {
        $parentFull = "$parentFull\"
    }
    return $childFull.StartsWith($parentFull, [System.StringComparison]::OrdinalIgnoreCase)
}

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
    $sum = 0
    if ($null -ne $measure.Sum) {
        $sum = $measure.Sum
    }
    return [pscustomobject]@{
        path = $Path
        exists = $true
        fileCount = @($files).Count
        sizeMB = [math]::Round(($sum / 1MB), 2)
    }
}

function Invoke-RobustCopy {
    param(
        [Parameter(Mandatory=$true)][string]$Source,
        [Parameter(Mandatory=$true)][string]$Destination,
        [Parameter(Mandatory=$true)][bool]$ExecuteCopy
    )

    $sourceFull = Convert-ToFullPath -Path $Source
    $destFull = Convert-ToFullPath -Path $Destination

    if (-not (Test-Path -LiteralPath $sourceFull)) {
        Write-Warning "Missing source, skipping: $sourceFull"
        return
    }

    if (-not $ExecuteCopy) {
        Write-Host "DRY COPY: $sourceFull -> $destFull"
        return
    }

    $item = Get-Item -LiteralPath $sourceFull -Force
    if ($item.PSIsContainer) {
        New-Item -ItemType Directory -Path $destFull -Force | Out-Null
        Get-ChildItem -LiteralPath $sourceFull -Force | Copy-Item -Destination $destFull -Recurse -Force
    } else {
        $parent = Split-Path -Parent $destFull
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
        Copy-Item -LiteralPath $sourceFull -Destination $destFull -Force
    }
}

function Invoke-Git {
    param(
        [Parameter(Mandatory=$true)][string]$Repo,
        [Parameter(Mandatory=$true)][string[]]$Args,
        [Parameter(Mandatory=$true)][bool]$ExecuteCommand
    )

    $argText = $Args -join " "
    if (-not $ExecuteCommand) {
        Write-Host "DRY GIT: git -C $Repo $argText"
        return
    }

    & git -C $Repo @Args
    if ($LASTEXITCODE -ne 0) {
        throw "git command failed: git -C $Repo $argText"
    }
}

$SourceRepo = Convert-ToFullPath -Path $SourceRepo
$CompanionOpenProp = Convert-ToFullPath -Path $CompanionOpenProp
$TargetRepo = Convert-ToFullPath -Path $TargetRepo
$ArtifactRoot = Convert-ToFullPath -Path $ArtifactRoot
$ReferenceRoot = Convert-ToFullPath -Path $ReferenceRoot

if (-not (Test-Path -LiteralPath $SourceRepo)) {
    throw "SourceRepo does not exist: $SourceRepo"
}

if (Test-IsSubPath -Child $TargetRepo -Parent $SourceRepo) {
    throw "Refusing target inside source repo: $TargetRepo"
}
if (Test-IsSubPath -Child $ArtifactRoot -Parent $SourceRepo) {
    throw "Refusing artifact root inside source repo: $ArtifactRoot"
}
if (Test-IsSubPath -Child $ReferenceRoot -Parent $SourceRepo) {
    throw "Refusing reference root inside source repo: $ReferenceRoot"
}

$targetExists = Test-Path -LiteralPath $TargetRepo
if ($Execute -and $targetExists -and -not $AllowExistingTarget) {
    throw "TargetRepo already exists. Use -AllowExistingTarget only after reviewing contents: $TargetRepo"
}

$sourceKeep = @(
    @{ source = "tools"; destination = "tools" },
    @{ source = "config"; destination = "config" },
    @{ source = "plans"; destination = "plans" },
    @{ source = "CSE_files"; destination = "CSE_files" },
    @{ source = "AGENTS.md"; destination = "AGENTS.md" },
    @{ source = "README.md"; destination = "README.md" },
    @{ source = ".gitignore"; destination = ".gitignore" }
)

$openPropKeep = @(
    @{ source = "README.md"; destination = "openprop_status\README.md" },
    @{ source = "plans"; destination = "openprop_status\plans" },
    @{ source = "tools"; destination = "openprop_status\tools" }
)

if ($CopyOpenPropSource) {
    $openPropKeep += @{ source = "OpenProp_v334"; destination = "external\OpenProp_v334" }
}

$artifactDirs = @(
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

$referenceDirs = @(
    "resources"
)

$gitIgnoreAdditions = @(
    "",
    "# Heavy binary solver outputs",
    "*.cas.h5",
    "*.dat.h5",
    "*.msh.h5",
    "*.res",
    "*.def",
    "*.agdb",
    "*.pmdb",
    "*.mechdb",
    "*.wbpj",
    "*.fdb",
    "*.sat",
    "*.step",
    "*.stp",
    "*.iges",
    "*.igs",
    "*.stl",
    "",
    "# Generated analysis roots",
    "pyfluent_*_runs/",
    "pyfluent_wall_split_probe/",
    "workbench_runs/",
    "caeses_runs/",
    "openwater_domain_runs/",
    "turbogrid_*_runs/",
    "cfx_build_runs/",
    "cfx_solve_runs/",
    "local_runs/",
    "remote_runs/",
    "scratch/",
    "backup/",
    "review_projects/",
    "visuals/",
    "",
    "# Local reference libraries and logs",
    "resources/",
    "*.log"
)

$manifest = [ordered]@{
    dryRunOnly = -not [bool]$Execute
    generatedAtLocal = (Get-Date).ToString("s")
    sourceRepo = $SourceRepo
    companionOpenProp = $CompanionOpenProp
    targetRepo = $TargetRepo
    artifactRoot = $ArtifactRoot
    referenceRoot = $ReferenceRoot
    options = [ordered]@{
        copyArtifacts = [bool]$CopyArtifacts
        copyReferenceLibrary = [bool]$CopyReferenceLibrary
        copyOpenPropSource = [bool]$CopyOpenPropSource
        initializeGit = -not [bool]$SkipGitInit
        allowExistingTarget = [bool]$AllowExistingTarget
        stageInitial = [bool]$StageInitial
        execute = [bool]$Execute
    }
    summaries = [ordered]@{
        sourceRepo = Get-PathSummary -Path $SourceRepo
        companionOpenProp = Get-PathSummary -Path $CompanionOpenProp
        targetExists = $targetExists
        artifactRootExists = Test-Path -LiteralPath $ArtifactRoot
        referenceRootExists = Test-Path -LiteralPath $ReferenceRoot
    }
    sourceCopies = @()
    companionCopies = @()
    artifactCopies = @()
    referenceCopies = @()
    gitIgnoreAdditions = $gitIgnoreAdditions
}

foreach ($entry in $sourceKeep) {
    $manifest.sourceCopies += [pscustomobject]@{
        from = Join-Path $SourceRepo $entry.source
        to = Join-Path $TargetRepo $entry.destination
    }
}

foreach ($entry in $openPropKeep) {
    $manifest.companionCopies += [pscustomobject]@{
        from = Join-Path $CompanionOpenProp $entry.source
        to = Join-Path $TargetRepo $entry.destination
    }
}

foreach ($dir in $artifactDirs) {
    $manifest.artifactCopies += [pscustomobject]@{
        from = Join-Path $SourceRepo $dir
        to = Join-Path $ArtifactRoot $dir
        enabled = [bool]$CopyArtifacts
    }
}

foreach ($dir in $referenceDirs) {
    $manifest.referenceCopies += [pscustomobject]@{
        from = Join-Path $SourceRepo $dir
        to = Join-Path $ReferenceRoot $dir
        enabled = [bool]$CopyReferenceLibrary
    }
}

if ($AsJson) {
    $manifest | ConvertTo-Json -Depth 8
    return
}

Write-Host "COPY-FIRST MIGRATION PLAN" -ForegroundColor Cyan
Write-Host "Mode: $(if ($Execute) { 'EXECUTE' } else { 'DRY RUN' })"
Write-Host "Source repo:      $SourceRepo"
Write-Host "Companion folder: $CompanionOpenProp"
Write-Host "Target repo:      $TargetRepo"
Write-Host "Artifact root:    $ArtifactRoot"
Write-Host "Reference root:   $ReferenceRoot"
Write-Host ""
Write-Host "Source/docs/config copies:"
foreach ($copy in $manifest.sourceCopies) {
    Invoke-RobustCopy -Source $copy.from -Destination $copy.to -ExecuteCopy ([bool]$Execute)
}
Write-Host ""
Write-Host "Companion openprop copies:"
foreach ($copy in $manifest.companionCopies) {
    Invoke-RobustCopy -Source $copy.from -Destination $copy.to -ExecuteCopy ([bool]$Execute)
}

if ($CopyArtifacts) {
    Write-Host ""
    Write-Host "Artifact copies:"
    foreach ($copy in $manifest.artifactCopies) {
        Invoke-RobustCopy -Source $copy.from -Destination $copy.to -ExecuteCopy ([bool]$Execute)
    }
} else {
    Write-Host ""
    Write-Host "Artifacts are listed in the manifest but will not be copied unless -CopyArtifacts is used."
}

if ($CopyReferenceLibrary) {
    Write-Host ""
    Write-Host "Reference-library copies:"
    foreach ($copy in $manifest.referenceCopies) {
        Invoke-RobustCopy -Source $copy.from -Destination $copy.to -ExecuteCopy ([bool]$Execute)
    }
} else {
    Write-Host "Reference libraries are listed in the manifest but will not be copied unless -CopyReferenceLibrary is used."
}

if ($Execute) {
    New-Item -ItemType Directory -Path $TargetRepo -Force | Out-Null
    $manifestPath = Join-Path $TargetRepo "MIGRATION_MANIFEST_20260604.json"
    $manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $manifestPath -Encoding UTF8

    $ignorePath = Join-Path $TargetRepo ".gitignore"
    $existingIgnore = ""
    if (Test-Path -LiteralPath $ignorePath) {
        $existingIgnore = Get-Content -LiteralPath $ignorePath -Raw
    }
    foreach ($line in $gitIgnoreAdditions) {
        if ($line -eq "" -or -not $existingIgnore.Contains($line)) {
            Add-Content -LiteralPath $ignorePath -Value $line
        }
    }

    if (-not $SkipGitInit) {
        if (-not (Test-Path -LiteralPath (Join-Path $TargetRepo ".git"))) {
            & git -C $TargetRepo init
            if ($LASTEXITCODE -ne 0) {
                throw "git init failed in $TargetRepo"
            }
        }
        Invoke-Git -Repo $TargetRepo -Args @("config", "user.name", "Codex") -ExecuteCommand $true
        Invoke-Git -Repo $TargetRepo -Args @("config", "user.email", "codex@local") -ExecuteCommand $true
        if ($StageInitial) {
            Invoke-Git -Repo $TargetRepo -Args @("add", "--", ".") -ExecuteCommand $true
            Invoke-Git -Repo $TargetRepo -Args @("status", "--short") -ExecuteCommand $true
        }
    }
} else {
    Write-Host ""
    Write-Host "Git setup commands:"
    if ($SkipGitInit) {
        Write-Host "DRY GIT: skipped because -SkipGitInit is set"
    } else {
        Write-Host "DRY GIT: git -C $TargetRepo init"
        Write-Host "DRY GIT: git -C $TargetRepo config user.name Codex"
        Write-Host "DRY GIT: git -C $TargetRepo config user.email codex@local"
        if ($StageInitial) {
            Write-Host "DRY GIT: git -C $TargetRepo add -- ."
            Write-Host "DRY GIT: git -C $TargetRepo status --short"
        }
    }
}

Write-Host ""
Write-Host "Done. No source files are deleted by this script."
