# CAESES44 User TIP0.15 Gearcase Object-Path Probe Run - 2026-05-30

Status: `RAN_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT`

## Source

- Source CAESES project: `C:\caeses\propeller.fdb`
- Local evidence folder: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_object_path_probe_20260530_inventory_003`
- Remote evidence folder: `C:\Users\ohara\codex_cse_runs\caeses_object_path_probe\caeses44_object_path_probe_20260530_inventory_003`

## Result

The batch inventory command `|02_solid|final.getSuppliers(true)` did not show any dedicated `gearcase`, `nosecone`, or `nose_cone` object path. The only default probe candidates that could be exported were diagnostic fallbacks:

| Object path | Role | Local STEP |
|---|---|---|
| `|02_solid|hub` | Diagnostic only; rotating/native hub scope, not stationary gearcase | `caeses_runs\caeses44_object_path_probe_20260530_inventory_003\exports\gearcase_object_probe_8_02_solid_hub.step` |
| `|02_solid|final` | Diagnostic only; full propeller object | `caeses_runs\caeses44_object_path_probe_20260530_inventory_003\exports\gearcase_object_probe_9_02_solid_final.step` |

No production gearcase/nose-cone STEP exists from this `.fdb` yet, so the gearcase domain gate is intentionally not run.

## Operational Note

`CAESES_crt.exe` printed `ready` but did not return to the wrapper before the local command timeout in repeated runs. No CAESES process was left running afterward. The local `object_path_probe_summary.json` was written from copied remote stdout/FSC/STEP evidence, not from the wrapper's normal summary path.

## Industry-Standard Decision

Do not use `|02_solid|hub` or `|02_solid|final` as the stationary outboard fairing. For a valid outboard gearcase branch, CAESES needs a dedicated parametric fairing/nose-cone object that remains separately exportable and separately reportable as `gearcase_wall`. The rotating propeller shaft-torque report must remain limited to rotating propeller surfaces.

## Next Action

Expose or create a dedicated CAESES object such as `|02_solid|gearcase_final` or `|02_solid|gearcase_solid`, then rerun `tools\invoke-caeses44-object-path-probe.ps1` and, only if that object exports as a non-empty STEP, run `tools\invoke-caeses44-gearcase-domain-gate.ps1`.
