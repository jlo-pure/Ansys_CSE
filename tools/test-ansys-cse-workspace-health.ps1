param(
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_WORKSPACE_HEALTH_latest.json"),
  [int]$R4Bgd11ElementCount = 324000,
  [switch]$SkipRemotePackageSync,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$cseRoot = Join-Path $repoRoot "CSE_files"
$checks = New-Object System.Collections.Generic.List[object]

function Add-HealthCheck {
  param(
    [Parameter(Mandatory=$true)][string]$Name,
    [Parameter(Mandatory=$true)][string]$Status,
    [string]$Summary = "",
    [object]$Details = $null
  )
  $script:checks.Add([ordered]@{
    name = $Name
    status = $Status
    summary = $Summary
    details = $Details
  }) | Out-Null
}

function Invoke-HealthScript {
  param(
    [Parameter(Mandatory=$true)][string]$Name,
    [Parameter(Mandatory=$true)][scriptblock]$ScriptBlock
  )
  try {
    return & $ScriptBlock
  }
  catch {
    Add-HealthCheck -Name $Name -Status "fail" -Summary $_.Exception.Message -Details ([ordered]@{
      exceptionType = $_.Exception.GetType().FullName
      scriptStackTrace = $_.ScriptStackTrace
    })
    return $null
  }
}

$cseCheck = Invoke-HealthScript -Name "cse_static" -ScriptBlock {
  $output = & (Join-Path $PSScriptRoot "check-cse.ps1") -Files (Join-Path $cseRoot "CW_8.cse"), (Join-Path $cseRoot "TW_7.cse"), (Join-Path $cseRoot "automotive_helpers.cse") 2>&1
  $exit = $LASTEXITCODE
  if ($exit -eq 0) {
    Add-HealthCheck -Name "cse_static" -Status "pass" -Summary "CW_8.cse, TW_7.cse, and automotive_helpers.cse passed static checks." -Details ([ordered]@{ output = @($output | ForEach-Object { [string]$_ }) })
  }
  else {
    Add-HealthCheck -Name "cse_static" -Status "fail" -Summary "CSE static check failed." -Details ([ordered]@{ exitCode = $exit; output = @($output | ForEach-Object { [string]$_ }) })
  }
}

$vistaTfCseCheck = Invoke-HealthScript -Name "vista_tf_cse_static" -ScriptBlock {
  $status = & (Join-Path $PSScriptRoot "test-vista-tf-cse.ps1")
  if ([string]$status.status -eq "pass") {
    Add-HealthCheck -Name "vista_tf_cse_static" -Status "pass" -Summary "CSE_files\save\VistaTFCentrifugalCompressorReport.cse passed dedicated static checks." -Details $status
  }
  else {
    Add-HealthCheck -Name "vista_tf_cse_static" -Status "fail" -Summary "Vista TF CSE static check failed." -Details $status
  }
}

$vistaTfOverlayCheck = Invoke-HealthScript -Name "vista_tf_overlay_static" -ScriptBlock {
  $path = Join-Path $cseRoot "save\VistaTF_AutomotiveCW_OutputOverlay_1.cse"
  $output = & (Join-Path $PSScriptRoot "check-cse.ps1") -Files $path 2>&1
  $exit = $LASTEXITCODE
  if ($exit -eq 0) {
    Add-HealthCheck -Name "vista_tf_overlay_static" -Status "pass" -Summary "CSE_files\save\VistaTF_AutomotiveCW_OutputOverlay_1.cse passed static checks." -Details ([ordered]@{ output = @($output | ForEach-Object { [string]$_ }) })
  }
  else {
    Add-HealthCheck -Name "vista_tf_overlay_static" -Status "fail" -Summary "Vista TF scalar overlay static check failed." -Details ([ordered]@{ exitCode = $exit; output = @($output | ForEach-Object { [string]$_ }) })
  }
}

$psParse = Invoke-HealthScript -Name "powershell_parse" -ScriptBlock {
  $parseFailures = New-Object System.Collections.Generic.List[object]
  $scripts = @(Get-ChildItem -LiteralPath (Join-Path $repoRoot "tools") -Filter "*.ps1" -File | Sort-Object FullName)
  foreach ($script in $scripts) {
    $tokens = $null
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$errors) | Out-Null
    if ($errors.Count -gt 0) {
      $parseFailures.Add([ordered]@{
        path = $script.FullName
        errors = @($errors | ForEach-Object { [string]$_ })
      }) | Out-Null
    }
  }
  if ($parseFailures.Count -eq 0) {
    Add-HealthCheck -Name "powershell_parse" -Status "pass" -Summary ("Parsed {0} PowerShell tool scripts." -f $scripts.Count) -Details ([ordered]@{ scriptCount = $scripts.Count })
  }
  else {
    Add-HealthCheck -Name "powershell_parse" -Status "fail" -Summary ("PowerShell parse failed for {0} script(s)." -f $parseFailures.Count) -Details ([ordered]@{ failures = @($parseFailures.ToArray()) })
  }
}

$jsonParse = Invoke-HealthScript -Name "json_parse" -ScriptBlock {
  $jsonPaths = @(
    "config\cfd-pipeline.json",
    "plans\CODEX_TT_650_67MM_REV4_r4bgd11_pre_cfx_readiness_latest.json",
    "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_confirmation.json",
    "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_package_manifest_latest.json",
    "plans\CODEX_TT_650_67MM_PROCESS_BASELINE.json",
    "plans\CODEX_TT_650_67MM_PROCESS_HYGIENE_latest.json"
  ) | ForEach-Object { Join-Path $repoRoot $_ }
  $failures = New-Object System.Collections.Generic.List[object]
  $checked = New-Object System.Collections.Generic.List[string]
  foreach ($path in $jsonPaths) {
    if (-not (Test-Path -LiteralPath $path)) {
      $failures.Add([ordered]@{ path = $path; error = "File missing." }) | Out-Null
      continue
    }
    try {
      Get-Content -Raw -LiteralPath $path | ConvertFrom-Json | Out-Null
      $checked.Add($path) | Out-Null
    }
    catch {
      $failures.Add([ordered]@{ path = $path; error = $_.Exception.Message }) | Out-Null
    }
  }
  if ($failures.Count -eq 0) {
    Add-HealthCheck -Name "json_parse" -Status "pass" -Summary ("Parsed {0} key JSON file(s)." -f $checked.Count) -Details ([ordered]@{ files = @($checked.ToArray()) })
  }
  else {
    Add-HealthCheck -Name "json_parse" -Status "fail" -Summary ("JSON parse failed for {0} file(s)." -f $failures.Count) -Details ([ordered]@{ failures = @($failures.ToArray()) })
  }
}

$openpropRegression = Invoke-HealthScript -Name "openprop_regression" -ScriptBlock {
  $status = & (Join-Path $PSScriptRoot "test-openprop-regression.ps1") -PassThru
  if ([string]$status.status -eq "pass") {
    Add-HealthCheck -Name "openprop_regression" -Status "pass" -Summary $status.summary -Details $status
  }
  else {
    Add-HealthCheck -Name "openprop_regression" -Status "fail" -Summary $status.summary -Details $status
  }
}

$readiness = Invoke-HealthScript -Name "r4bgd11_readiness" -ScriptBlock {
  $visualConfirmationPath = Join-Path $repoRoot "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_confirmation.json"
  $visualConfirmed = $false
  if (Test-Path -LiteralPath $visualConfirmationPath) {
    $confirmation = Get-Content -Raw -LiteralPath $visualConfirmationPath | ConvertFrom-Json
    $visualConfirmed = [bool]$confirmation.confirmed -and ([string]$confirmation.status -eq "pass")
  }
  if ($visualConfirmed) {
    $status = & (Join-Path $PSScriptRoot "test-r4bgd11-pre-cfx-readiness.ps1") -ElementCount $R4Bgd11ElementCount -VisualConfirmed -PassThru
  }
  else {
    $status = & (Join-Path $PSScriptRoot "test-r4bgd11-pre-cfx-readiness.ps1") -ElementCount $R4Bgd11ElementCount -PassThru
  }
  $healthyBlocked = [bool]$status.ReadyForVisualInspection -and -not [bool]$status.VisualConfirmed -and -not [bool]$status.ReadyForCfxKeDiagnostic
  $healthyReady = [bool]$status.ReadyForVisualInspection -and [bool]$status.VisualConfirmed -and [bool]$status.ReadyForCfxKeDiagnostic
  if ($healthyBlocked) {
    Add-HealthCheck -Name "r4bgd11_readiness" -Status "pass" -Summary "R4BGD11 is ready for visual inspection and correctly blocked from CFX." -Details $status
  }
  elseif ($healthyReady) {
    Add-HealthCheck -Name "r4bgd11_readiness" -Status "pass" -Summary "R4BGD11 visual gate is passed and guarded k-epsilon setup is allowed." -Details $status
  }
  else {
    Add-HealthCheck -Name "r4bgd11_readiness" -Status "fail" -Summary "R4BGD11 readiness state is not valid for the current workflow." -Details $status
  }
}

if ($SkipRemotePackageSync) {
  Add-HealthCheck -Name "r4bgd11_remote_package" -Status "skip" -Summary "Remote visual package sync/check skipped by request." -Details $null
}
else {
  $package = Invoke-HealthScript -Name "r4bgd11_remote_package" -ScriptBlock {
    $sync = & (Join-Path $PSScriptRoot "sync-r4bgd11-visual-package.ps1") -PassThru
    if ([bool]$sync.HashMatch -and [int]$sync.FileCount -eq [int]$sync.ExpectedFileCount) {
      Add-HealthCheck -Name "r4bgd11_remote_package" -Status "pass" -Summary ("Remote package verified: {0}/{1} files hash-matched." -f $sync.FileCount, $sync.ExpectedFileCount) -Details $sync
    }
    else {
      Add-HealthCheck -Name "r4bgd11_remote_package" -Status "fail" -Summary "Remote visual package verification failed." -Details $sync
    }
  }
}

$processHygiene = Invoke-HealthScript -Name "cfd_process_hygiene" -ScriptBlock {
  $status = & (Join-Path $PSScriptRoot "test-cfd-process-hygiene.ps1") -FailOnUnexpected -PassThru
  if (-not [bool]$status.hasUnexpectedActiveCfdProcess) {
    Add-HealthCheck -Name "cfd_process_hygiene" -Status "pass" -Summary $status.summary -Details $status
  }
  else {
    Add-HealthCheck -Name "cfd_process_hygiene" -Status "fail" -Summary $status.summary -Details $status
  }
}

$gitDiffCheck = Invoke-HealthScript -Name "git_diff_check" -ScriptBlock {
  $oldErrorActionPreference = $ErrorActionPreference
  try {
    $ErrorActionPreference = "Continue"
    $output = & git -c core.safecrlf=false diff --check 2>&1
    $exit = $LASTEXITCODE
  }
  finally {
    $ErrorActionPreference = $oldErrorActionPreference
  }
  if ($exit -eq 0) {
    Add-HealthCheck -Name "git_diff_check" -Status "pass" -Summary "git diff --check passed." -Details ([ordered]@{ output = @($output | ForEach-Object { [string]$_ }) })
  }
  else {
    Add-HealthCheck -Name "git_diff_check" -Status "fail" -Summary "git diff --check failed." -Details ([ordered]@{ exitCode = $exit; output = @($output | ForEach-Object { [string]$_ }) })
  }
}

$pycacheCheck = Invoke-HealthScript -Name "pycache_check" -ScriptBlock {
  $dirs = @(Get-ChildItem -LiteralPath $repoRoot -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
  if ($dirs.Count -eq 0) {
    Add-HealthCheck -Name "pycache_check" -Status "pass" -Summary "No __pycache__ directories found." -Details ([ordered]@{ paths = @() })
  }
  else {
    Add-HealthCheck -Name "pycache_check" -Status "fail" -Summary ("Found {0} __pycache__ directorie(s)." -f $dirs.Count) -Details ([ordered]@{ paths = $dirs })
  }
}

$failed = @($checks | Where-Object { $_.status -eq "fail" })
$skipped = @($checks | Where-Object { $_.status -eq "skip" })
$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  repoRoot = $repoRoot
  status = if ($failed.Count -eq 0) { "pass" } else { "fail" }
  checkCount = $checks.Count
  failedCount = $failed.Count
  skippedCount = $skipped.Count
  summary = if ($failed.Count -eq 0) {
    "Workspace health checks passed."
  }
  else {
    "Workspace health checks failed: " + (($failed | ForEach-Object { $_.name }) -join ", ")
  }
  checks = @($checks.ToArray())
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
$result | ConvertTo-Json -Depth 14 | Set-Content -LiteralPath $OutputPath -Encoding ASCII

if ($PassThru) { return [pscustomobject]$result }

[pscustomobject]$result | Format-List generatedAtLocal,status,checkCount,failedCount,skippedCount,summary
$checks | ForEach-Object {
  [pscustomobject]@{
    Name = $_.name
    Status = $_.status
    Summary = $_.summary
  }
} | Format-Table -AutoSize

if ($FailOnError -and $failed.Count -gt 0) {
  exit 1
}
