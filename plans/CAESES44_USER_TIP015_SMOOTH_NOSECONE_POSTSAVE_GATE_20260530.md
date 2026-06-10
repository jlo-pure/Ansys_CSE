# CAESES 4.4 TIP0.15 Smooth Nose-Cone Post-Save Gate

Status: `SMOOTH_NOSECONE_POSTSAVE_GATE_READY_NOT_RUN`

This adds a safe handoff gate for the manual CAESES edit where the flat upstream hub face is replaced by a smooth outboard-style nose-cone or gearcase fairing.

## Why This Gate Exists

The CFD issue isolated on 2026-05-30 was not blade torque selection; the flat axial hub face produced a large artificial axial-pressure contribution with almost no torque. A smooth nose cone is therefore the right geometry direction for an outboard-condition branch. The important CFD split is that the fairing/gearcase must remain separately reportable from the rotating propeller walls.

The gate intentionally does not mutate the `.fdb`. It only checks whether the left CFD host is safe to probe, then calls the existing object-path exporter. If a dedicated gearcase STEP is found, it runs the shape acceptance gate before any stationary-domain gate can run.

Use `-PreflightOnly` when you only want to confirm the file is saved, stable, unlocked, and not open in CAESES. That mode stops before launching `CAESES_crt.exe`, so it does not consume a CAESES batch license.

## Script

`C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-smooth-nosecone-postsave-gate.ps1`

Default source:

`C:\caeses\propeller.fdb`

Preferred production object:

`|02_solid|gearcase_final`

## Safety Rules

The wrapper blocks by default when any of these are true:

- `CAESES*` process is still open on the CFD host.
- `C:\caeses\propeller.pid` exists.
- `C:\caeses\propeller.fdb` does not exist.
- The `.fdb` was modified less than `10` seconds ago.

It does not call `Stop-Process`, does not close CAESES, does not reboot the CFD PC, and does not use internet access.

## Default Command

```powershell
.\tools\invoke-caeses44-smooth-nosecone-postsave-gate.ps1 `
  -RunId caeses44_user_tip015_smooth_nosecone_postsave_001 `
  -PassThru
```

Optional chained domain gate, only after the dedicated gearcase STEP exists and the shape gate accepts it:

```powershell
.\tools\invoke-caeses44-smooth-nosecone-postsave-gate.ps1 `
  -RunId caeses44_user_tip015_smooth_nosecone_postsave_domain_001 `
  -RunDomainGate `
  -PassThru
```

Readiness check without launching CAESES batch:

```powershell
.\tools\invoke-caeses44-smooth-nosecone-postsave-gate.ps1 `
  -RunId caeses44_user_tip015_smooth_nosecone_preflight_001 `
  -PreflightOnly `
  -PassThru
```

## Pass Criteria

- Preflight reports `fdbExists=true`.
- Preflight reports `caesesProcessCount=0` unless `-AllowOpenCaeses` is explicitly chosen.
- Preflight reports `pidExists=false` unless `-AllowPidFile` is explicitly chosen.
- `-PreflightOnly` returns `PREFLIGHT_READY_NO_PROBE` and does not run `CAESES_crt.exe`.
- Object-path probe exports a non-empty dedicated fairing STEP.
- Production object path is not `|02_solid|hub` and not `|02_solid|final`.
- Shape acceptance returns `SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE`.
- `-RunDomainGate` is blocked with `BLOCKED_SHAPE_GATE_NOT_READY` unless the shape gate passes.

## Industry Decision

For a prop-only ITTC-style open-water coefficient, exclude stationary fairing/gearcase loads from propeller thrust and shaft torque. For an outboard-system branch, include the smooth fairing/gearcase as a stationary wall named `gearcase_wall` and report it separately from rotating blade and hub walls. DOE/RSO remains blocked until the object-path, shape, stationary-domain, wall-zone, mesh, y+, signed-MRF, separated-reporting, and reference-data gates pass.
