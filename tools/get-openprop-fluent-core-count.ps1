param(
  [int]$ElementCount = 0,
  [string]$SummaryPath = "",
  [int]$ElementsPerCore = 60000,
  [int]$MinCores = 1,
  [int]$MaxCores = 12,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function Get-ElementCountFromObject {
  param([Parameter(Mandatory=$true)]$Value)
  if ($null -eq $Value) { return 0 }
  if ($Value -is [array]) {
    foreach ($item in $Value) {
      $found = Get-ElementCountFromObject -Value $item
      if ($found -gt 0) { return $found }
    }
    return 0
  }
  if ($Value -isnot [psobject]) { return 0 }

  foreach ($name in @("cells", "cellCount", "volumeCellCount", "elementCount", "meshElementCount")) {
    if ($Value.PSObject.Properties.Name -contains $name) {
      $candidate = [int]([double]$Value.$name)
      if ($candidate -gt 0) { return $candidate }
    }
  }

  foreach ($prop in $Value.PSObject.Properties) {
    if ($prop.Value -is [psobject] -or $prop.Value -is [array]) {
      $found = Get-ElementCountFromObject -Value $prop.Value
      if ($found -gt 0) { return $found }
    }
  }
  return 0
}

if ($ElementCount -le 0 -and $SummaryPath) {
  if (-not (Test-Path -LiteralPath $SummaryPath)) { throw "SummaryPath not found: $SummaryPath" }
  $summary = Get-Content -Raw -LiteralPath $SummaryPath | ConvertFrom-Json
  $ElementCount = Get-ElementCountFromObject -Value $summary
}

if ($ElementCount -le 0) {
  throw "Provide -ElementCount or a -SummaryPath containing a cells/element count."
}

$cores = Get-CfdRecommendedCoreCount -ElementCount $ElementCount -ElementsPerCore $ElementsPerCore -MinCores $MinCores -MaxCores $MaxCores
$result = [ordered]@{
  elementCount = $ElementCount
  elementsPerCore = $ElementsPerCore
  minCores = $MinCores
  maxCores = $MaxCores
  recommendedCores = $cores
}

if ($PassThru) {
  [pscustomobject]$result
} else {
  "Element count: $ElementCount"
  "Elements/core rule: floor(elementCount / $ElementsPerCore), clamped to $MinCores..$MaxCores"
  "Recommended Fluent cores: $cores"
}
