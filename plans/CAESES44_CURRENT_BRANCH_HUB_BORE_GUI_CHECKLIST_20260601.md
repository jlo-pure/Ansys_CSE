# CAESES44 Current Branch Hub-Bore GUI Checklist - 2026-06-01

Status: `CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_READY`

## Purpose

Use this checklist to edit the current CAESES 4.4 propeller file in place so the stationary outboard nose-cap also plugs the central hub bore. The goal is to remove Fluent's large unclassified rotating wall `_169` before another baseline convergence run.

## File

Open: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Do not edit `C:\caeses\propeller.fdb` for this branch. Save this same `.fdb`, then close CAESES before Codex runs probes.

## Industry-Standard Check

Use CAESES as the geometry master, keep the axisymmetric outboard nose/bore plug as stationary gearcase_wall installed geometry, and release Fluent convergence/DOE only after wall labels, MRF setup, and separated load reports are clean.

## Current Blocker

- Wall: `rotating_fluid-solid:1-stationary_fluid-solid_169`
- Area: `0.02473582168349564` m2
- Area / coefficient surface area: `0.18929697250403932`

## Quick Repair Sequence

| Step | Action | Pass Check |
|---:|---|---|
| `1` | Open only C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb in CAESES 4.4. | The current 15x23p branch opens; do not use C:\caeses\propeller.fdb. |
| `2` | Preserve the propeller controls; do not change pitch, blade, skew/rake, tip, or hub parameters during this repair. | RADIUS=190.5, NOB=3, TIP_PARAMETER=0.15, TIP_SMOOTHING=0.15, RAKE_TIP=0.15, SKEW_TIP=0.30 remain unchanged. |
| `3` | Update or recreate GearcaseNoseConeBrep from the scaffold so it includes the stationary central bore plug. | The feature has hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ, and wallColor arguments. |
| `4` | Bind hubBoreRadius to GEARCASE_BORE_PLUG_RADIUS=25.7175 mm and boreAftZ to GEARCASE_BORE_AFT_Z=50.8 mm or the hub aft-face expression. | The stationary plug extends through the hub bore instead of leaving an internal fluid passage. |
| `5` | Expose the result as |02_solid|gearcase_final or |02_solid|gearcase|gearcase_final, with all nose and plug patches colored/named gearcase_wall. | The object is separate from |02_solid|final and visible as stationary installed geometry. |
| `6` | Visually inspect gearcase_final with the propeller shown: the flat hub face and center hole are covered, but the plug is not merged into the rotating propeller. | No apparent through-hole or unnamed/default wall patch remains at the hub center. |
| `7` | Save the same .fdb, then close CAESES before Codex probes it. | No CAESES process or propeller.pid should hold the project open. |
| `8` | Run the post-save/domain/mesh/topology gates; do not run MRF convergence until the topology gate reports no large unclassified rotating wall like _169. | readyForMesh and readyForFluentMrf stay false until the repaired geometry passes topology. |

## Checklist

| Phase | Step | Action | Expected | Why |
|---|---:|---|---|---|
| `preflight` | `1` | Open C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb in CAESES 4.4. | The current 15x23p branch opens normally. | The objective requires a clean .fdb; do not edit the stale sample file. |
| `preflight` | `2` | Confirm CAESES is editing this same file, not C:\caeses\propeller.fdb. | C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb | Prior branches can look similar; wrong-file edits waste the next probe. |
| `preflight` | `3` | Confirm existing propeller controls and do not change them during this repair. | RADIUS=190.5; RADIUS_HUB_NORMALIZED=0.3; NOB=3; TIP_PARAMETER=0.15; TIP_SMOOTHING=0.15; PITCH_DELTA=0.47855286751601; SKEW_TIP=0.30; RAKE_TIP=0.15; CHORD_AT_HUB=0.32; CAMBER_VALUE=0.03 | This repair is only for stationary hub-bore/nosecone topology. |
| `parameters` | `1` | Create or confirm parameter GEARCASE_BULLET_RADIUS under 00_parameters. | RADIUS * RADIUS_HUB_NORMALIZED = 57.15 mm | Matches the 4.5 inch hub radius. |
| `parameters` | `2` | Create or confirm parameter GEARCASE_NOSE_LENGTH. | 142.875 mm | Maintains the axisymmetric outboard nose-cap length. |
| `parameters` | `3` | Create or confirm parameter GEARCASE_TIP_RADIUS. | 5.0 mm | Keeps a finite nose radius instead of a singular point. |
| `parameters` | `4` | Create or confirm parameter GEARCASE_BLEND_LENGTH. | 7.5 mm | Keeps the hub shoulder to nose transition smooth. |
| `parameters` | `5` | Create parameter GEARCASE_BORE_PLUG_RADIUS. | 25.7175 mm | This stationary plug radius covers the central bore responsible for the _169 wall. |
| `parameters` | `6` | Create parameter GEARCASE_BORE_AFT_Z. | 50.8 mm, or bind to the native hub aft-face/Z_PLUS expression | The plug should extend aft through the hub bore so the rotating fluid does not see an internal bore passage. |
| `feature_definition` | `1` | Create or update Feature Definition GearcaseNoseConeBrep. | Persistent feature definition exists. | CAESES and Workbench design points need a regenerating geometry feature. |
| `feature_definition` | `2` | Add FDouble arguments hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ. | All FDouble arguments allow expressions. | These expose the geometry knobs needed for later ANSYS/CAESES parameter replay. |
| `feature_definition` | `3` | Add FColor argument wallColor. | wallColor is set to custom color/name gearcase_wall. | The ANSYS handoff relies on gearcase_wall staying separate from prop walls. |
| `feature_definition` | `4` | Paste the create-function scaffold from C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc. | Create function contains bore_outer_surface, bore_aft_cap_surface, bore_cyl_brep, and bore_aft_cap_brep. | The updated scaffold makes the stationary bore plug part of the BRep solid. |
| `feature_definition` | `5` | In Attributes, keep gearcase_final accessible and make it the type provider if CAESES asks. | gearcase_final is visible from outside the feature. | The object-path probe must find a BRep body, not just a wrapper feature. |
| `instance` | `1` | Instantiate GearcaseNoseConeBrep under 02_solid. | Preferred object path is |02_solid|gearcase_final; accepted fallback is |02_solid|gearcase|gearcase_final. | Keeps the stationary installed body separate from |02_solid|final. |
| `instance` | `2` | Bind hubRadius. | |00_parameters|GEARCASE_BULLET_RADIUS | Tracks hub radius if the prop hub ratio changes later. |
| `instance` | `3` | Bind noseLength, tipRadius, and blendLength. | |00_parameters|GEARCASE_NOSE_LENGTH; |00_parameters|GEARCASE_TIP_RADIUS; |00_parameters|GEARCASE_BLEND_LENGTH | Exposes the main nosecone controls for no-solve DP proof. |
| `instance` | `4` | Bind rootZ. | Prefer -|02_solid|hub|Z_MINUS; otherwise use -63.5 mm | Places the fairing root at the upstream hub face in the CAESES Z-axis convention. |
| `instance` | `5` | Bind hubBoreRadius and boreAftZ. | |00_parameters|GEARCASE_BORE_PLUG_RADIUS; |00_parameters|GEARCASE_BORE_AFT_Z | Closes the bore path that produced the large unclassified rotating wall. |
| `instance` | `6` | Bind wallColor. | gearcase_wall | Stationary installed load accounting depends on this wall identity. |
| `visual_qa` | `1` | Show |02_solid|gearcase_final by itself. | It is a solid-looking smooth nose cap plus central bore plug, not a surface sheet. | Shape gate will reject surface-only exports. |
| `visual_qa` | `2` | Show |02_solid|gearcase_final together with |02_solid|final. | The nose cap covers the flat hub face and the bore plug runs through the center hole without becoming part of the rotating prop object. | This is the physical water-only outboard baseline geometry. |
| `visual_qa` | `3` | Confirm the blades/hub parameters are unchanged. | RADIUS=190.5; RADIUS_HUB_NORMALIZED=0.3; NOB=3; TIP_PARAMETER=0.15; TIP_SMOOTHING=0.15; PITCH_DELTA=0.47855286751601; SKEW_TIP=0.30; RAKE_TIP=0.15; CHORD_AT_HUB=0.32; CAMBER_VALUE=0.03 | Do not mix blade design changes into the topology repair. |
| `visual_qa` | `4` | Confirm gearcase_wall color/name is applied to all nose and bore-plug patches. | No plug or cap patch is left with an unnamed/default wall identity. | Fluent must exclude gearcase_wall from KT/KQ/eta and shaft torque. |
| `save_close` | `1` | Save the same .fdb. | C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb | The post-save autogate checks the current branch timestamp. |
| `save_close` | `2` | Close CAESES before asking Codex to probe. | No CAESES process has the .fdb locked. | The user requested close-before-proceed behavior and it prevents stale/locked probe failures. |
| `codex_gate` | `1` | Run the current-branch post-save wrapper. | C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru | Proves the object path, shape, parameter readback, and current-source timestamp. |
| `codex_gate` | `2` | After shape pass, run the domain gate wrapper. | C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru | Builds the prepared fluid domain and verifies prop/gearcase wall separation. |
| `codex_gate` | `3` | After remesh and zero-iteration MRF audit, rerun topology gate. | python C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-rotating-wall-topology-gate.py --mrf-summary <new_zero_iteration_or_short_mrf_summary.json> | Baseline convergence remains blocked until no large unclassified rotating wall like _169 remains. |

## Post-Save Commands

Run only after CAESES is saved and closed:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

After object/shape proof passes:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru
```

After remesh and zero-iteration MRF setup audit:

```powershell
python C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-rotating-wall-topology-gate.py --mrf-summary <new_zero_iteration_or_short_mrf_summary.json>
```

## Gate Rules

- Baseline CFD remains blocked until the topology gate no longer reports a large unclassified rotating wall like `_169`.
- DOE/RSO remains blocked until a clean converged baseline exists.
- `gearcase_wall` stays out of prop-only KT/KQ/eta and shaft torque; report it separately as installed load.

## Artifacts

- Repair operator: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json`
- Feature scaffold: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`
- JSON: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.json`
- CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.csv`
