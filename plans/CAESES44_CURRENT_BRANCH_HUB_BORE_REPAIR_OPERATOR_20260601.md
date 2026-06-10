# CAESES44 Current Branch Hub-Bore Repair Operator - 2026-06-01

Status: `CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_READY_MANUAL_CAESES_EDIT_REQUIRED`

## Decision

Repair the current CAESES `.fdb` with a native axisymmetric stationary nose-cap plus central bore plug before any more baseline convergence or DOE/RSO work.

## Why

The rotating-wall topology gate is `CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR`. The offending wall is `rotating_fluid-solid:1-stationary_fluid-solid_169` with area `0.02473582168349564` m2, about `0.18929697250403932` of the intended coefficient surface area.

## Industry-Standard Check

The repair keeps CAESES as the geometry master and adds only the axisymmetric stationary fairing/shaft plug needed to remove nonphysical hub-bore wetted walls. This follows propeller open-water CFD practice: intended external wetted surfaces are modeled explicitly, appendage/fairing loads are separated, and optimization waits for a clean converged baseline.

## CAESES File

Open and edit: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Do not run probes or automation while CAESES has the file open. The next scripted step should run only after the manual edit is saved and CAESES is closed.

## Native Geometry Repair

- Keep `|02_solid|final` as the rotating propeller object.
- Create or update `|02_solid|gearcase_final` as the stationary installed body.
- Include the smooth nose cap and a central bore plug in that body/export scope.
- Color/name all fairing and bore-plug patches as `gearcase_wall`.
- Bind `hubBoreRadius` to `GEARCASE_BORE_PLUG_RADIUS = 25.7175 mm`.
- Bind `boreAftZ` to `GEARCASE_BORE_AFT_Z = 50.8 mm` or the native hub aft-face expression if available.

## Updated Scaffold

Use: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

Scaffold checks:

- `hasHubBoreRadiusArgument`: `PASS`
- `hasBoreAftZArgument`: `PASS`
- `hasBorePlugPoints`: `PASS`
- `hasBorePlugSurfaces`: `PASS`
- `hasBorePlugBreps`: `PASS`
- `borePlugIncludedInSolidSources`: `PASS`
- `wallColorAppliedToPlug`: `PASS`

## Gates After Manual Save

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

After shape/object proof passes:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru
```

After re-mesh and zero-iteration MRF setup audit:

```powershell
python C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-rotating-wall-topology-gate.py --mrf-summary <new_zero_iteration_or_short_mrf_summary.json>
```

## Pass Criteria Before Baseline

- current .fdb opens normally in CAESES 4.4
- key prop/nosecone/bore-plug parameters are visible under 00_parameters or the feature instance
- dedicated gearcase_final STEP/SAT exports include the stationary nose cap and bore plug
- prepared fluid-domain STEP meshes with BLs and separated wall labels
- zero-iteration MRF audit reports no large unclassified rotating wall like surface _169
- gearcase_wall is excluded from prop coefficients and shaft torque

## Source Artifacts

- Topology gate: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json`
- Repair operator JSON: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json`
- Repair operator CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.csv`
