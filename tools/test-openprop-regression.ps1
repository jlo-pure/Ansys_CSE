param(
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\OPENPROP_REGRESSION_latest.json"),
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$scriptPath = Join-Path $PSScriptRoot "test-openprop-regression.py"

if ([System.IO.Path]::IsPathRooted($OutputPath)) {
  $resolvedOutputPath = $OutputPath
}
else {
  $resolvedOutputPath = Join-Path $repoRoot $OutputPath
}

$oldDontWriteBytecode = $env:PYTHONDONTWRITEBYTECODE
try {
  $env:PYTHONDONTWRITEBYTECODE = "1"
  $pythonOutput = & python $scriptPath --repo-root $repoRoot --output $resolvedOutputPath 2>&1
  $pythonExit = $LASTEXITCODE
}
finally {
  if ($null -eq $oldDontWriteBytecode) {
    Remove-Item Env:\PYTHONDONTWRITEBYTECODE -ErrorAction SilentlyContinue
  }
  else {
    $env:PYTHONDONTWRITEBYTECODE = $oldDontWriteBytecode
  }
}

if (Test-Path -LiteralPath $resolvedOutputPath) {
  $result = Get-Content -Raw -LiteralPath $resolvedOutputPath | ConvertFrom-Json
}
else {
  $result = [pscustomobject]@{
    status = "fail"
    checkCount = 0
    failedCount = 1
    summary = "OpenProp regression script did not write an output JSON file."
    checks = @([pscustomobject]@{
      name = "openprop_regression_script"
      status = "fail"
      summary = "No output JSON was produced."
      details = [pscustomobject]@{
        exitCode = $pythonExit
        output = @($pythonOutput | ForEach-Object { [string]$_ })
      }
    })
  }
}

if ($PassThru) {
  return $result
}

$result | Format-List status,checkCount,failedCount,summary
$result.checks | ForEach-Object {
  [pscustomobject]@{
    Name = $_.name
    Status = $_.status
    Summary = $_.summary
  }
} | Format-Table -AutoSize

if (($pythonExit -ne 0 -or [string]$result.status -ne "pass") -and $pythonOutput.Count -gt 0) {
  $pythonOutput | ForEach-Object { [string]$_ }
}

if ($FailOnError -and ($pythonExit -ne 0 -or [string]$result.status -ne "pass")) {
  exit 1
}
