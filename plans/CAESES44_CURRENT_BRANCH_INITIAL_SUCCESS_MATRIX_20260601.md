# CAESES44 Current Branch Initial Success Matrix - 2026-06-01

Status: `CURRENT_BRANCH_INITIAL_SUCCESS_BLOCKED`

Source project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
Next gate: `manual_caeses_hub_bore_repair`
Next command: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md`

## Objective Matrix

| # | Status | Evidence | Next Action |
|---:|---|---|---|
| 1 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_STATUS_LATEST.json; actualSourceProjectExists=True; currentSourceEvidenceFresh=True; hubBoreRepairBlocked=True; nativeFeature=C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.json | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md |
| 2 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json; status=CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR; largeUnclassifiedRotatingWalls=1; gearcaseSeparatedForLoadAccounting=True | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md |
| 3 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json; installedSatScopeProofPass=True; actNoSolveReadbackP1P13=True; actNoSolveDpReplayP1P13=True; customActFallbackOnly=implicit | Refresh/replay ACT no-solve proof after the current .fdb passes the hub-bore topology gate. |
| 4 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json; meshStatus=CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS; readyForMesh=False; readyBeforeTopologyGate=True; mrfPropWallSelectionNamed=True; cpuRule=min(12, max(1, floor(element_count / 60000))) | Re-export/remesh only after the current CAESES bore-plug repair passes post-save and topology gates. |
| 5 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json; mrfInitializerPhysicsStatus=CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET; readyForFluentMrf=False; absEta0=0.9767221836885559; reverseFlowMaxPercent=63.8; operatingPoint=outboard_15x23_29mph_1520rpm | After repaired geometry is remeshed, run zero-iteration/short MRF setup audit before convergence. |
| 6 | `blocked` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json; readyForSecondOrderMrf=False; readyForSolverDoeRso=False; mrfInitializerPhysicsPass=False; regressionPass=False | Do not run baseline convergence until geometry topology and short-MRF setup audits pass. |
| 7 | `pass` | C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.json; readyForSolverDoeRso=False; manifestReadyForSolverDoeRso=False; regressionPass=False | Keep DOE/RSO blocked until items 1-6 pass from fresh current-branch evidence. |

## Objective Text

1. Clean native CAESES 4.4 parametric .fdb for the 15x23p prop that preserves prop parameters and exposes blade, tip, rake/skew, pitch, stationary nosecone, and hub-bore plug parameters.
2. Stationary axisymmetric outboard-style nosecone/bore-plug body modeled as separate gearcase_wall installed geometry, not merged into the rotating propeller, with no exposed hub bore or large unclassified rotating-domain wall.
3. Installed CAESES-to-ANSYS/Workbench path regenerates geometry through the preferred native ACT bridge, with custom ACT only as fallback, and proves parameter readback/no-solve design-point replay before CFD.
4. Prepared STEP/fluid-domain export meshes in Fluent with boundary layers, acceptable wall labels, separated prop/gearcase surfaces, and the agreed CPU-core rule.
5. No-iteration or short MRF setup audit proves rotation axis, torque origin, 1520 rpm / 29 mph operating point, stationary nosecone exclusion from prop coefficients, and clean prop-wall force/moment reporting.
6. First-order initializer and then a converged baseline open-water run produce physically plausible KT/KQ/eta with flat load monitors, acceptable mass balance/reverse-flow behavior, and documented separated prop-only versus installed loads.
7. DOE/RSO optimization remains blocked until the converged baseline and validation gates pass.

## Industry Decision

This matrix preserves the marine propeller CFD release order: native CAESES geometry and wall identity, then no-solve Workbench/ACT regeneration, then Fluent mesh and short MRF setup proof, then converged baseline validation, and only then DOE/RSO. The current branch must not optimize around an exposed hub-bore/internal rotating wall or physically impossible initializer coefficients.

## Files

- JSON: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601.json`
- CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601.csv`
