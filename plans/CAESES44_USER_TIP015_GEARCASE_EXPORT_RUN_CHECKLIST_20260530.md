# CAESES44 User TIP0.15 Gearcase Export Run Checklist - 2026-05-30

## Decision

`GEARCASE_EXPORT_GATE_READY_WAITING_FOR_ACTUAL_STEP`.

The tooling now has a repeatable path for a CAESES-native outboard gearcase/nose-cone branch once the `.fdb` contains a separately exportable fairing object.

## CAESES Export Requirements

1. Start from the current user-cleaned CAESES 4.4 `.fdb` branch and make one timestamped backup before editing.
2. Keep the propeller export object as `|02_solid|final` unless the CAESES model is intentionally reorganized.
3. Create or identify a separate gearcase/fairing export object path, preferably named clearly in CAESES as a gearcase/fairing body.
4. Export the propeller and gearcase/fairing as separate STEP files.
5. Keep the `.fdb`, `.fsc`, STEP files, stdout/stderr, and generated summaries together in one branch folder.

The batch exporter now supports `-ExportObjectPath`, so the same tool can export the propeller body and a separate CAESES gearcase body without editing the script.

## Command Pattern

Propeller STEP export:

```powershell
.\tools\invoke-caeses44-propeller-batch-export.ps1 `
  -PropFdbRemotePath "C:\path\to\propeller.fdb" `
  -ExportFormat step `
  -ExportObjectPath "|02_solid|final" `
  -OutputGeometryName "propeller_final.step" `
  -TipParameter 0.15 `
  -PassThru
```

Gearcase STEP export, after replacing the object path with the actual CAESES object:

```powershell
.\tools\invoke-caeses44-propeller-batch-export.ps1 `
  -PropFdbRemotePath "C:\path\to\propeller.fdb" `
  -ExportFormat step `
  -ExportObjectPath "|02_solid|gearcase_final" `
  -OutputGeometryName "gearcase_final.step" `
  -TipParameter 0.15 `
  -PassThru
```

Domain and wall-label gate:

```powershell
.\tools\invoke-caeses44-gearcase-domain-gate.ps1 `
  -PropStep "C:\path\to\propeller_final.step" `
  -GearcaseStep "C:\path\to\gearcase_final.step" `
  -PropAxis Z `
  -GearcaseAxis Same `
  -GearcaseRegionMode StationaryOnly `
  -PassThru
```

## Industry-Standard Sanity Check

Use `StationaryOnly` first. If the gearcase intersects the rotating MRF cylinder, fix the CAESES model or the MRF envelope before using the result. `CutBoth` is only an explicit diagnostic mode and needs stationary wall treatment in Fluent before any force or torque coefficient can be trusted.

## Pass Criteria

- Propeller STEP exists and is non-empty.
- Gearcase STEP exists and is non-empty.
- Domain gate status is `pass`.
- Domain summary contains `stationary_fluid_minus_gearcase`.
- Wall-label summary contains `gearcase_wall`.
- Fluent mesh/solve remains blocked until the separate prop and gearcase wall zones are recovered in Fluent and reported separately.
