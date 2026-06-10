# CAESES44 Current Branch Status Gate - 2026-05-31

Status: `CURRENT_BRANCH_STATUS_GATE_READY`

## Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-status.ps1 -PassThru
```

Preferred while editing/saving CAESES:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

Direct post-save probe after CAESES is already saved and closed:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

## Routing

| Row | Name | Status | Next Action |
|---|---|---|---|
| `status_script` | `current_branch_status` | `ready` | `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-status.ps1 -PassThru` |
| `status_script` | `wait_for_save_evidence` | `included` | `Use the newest wait-for-save poll as the source timestamp/process authority.` |
| `status_script` | `current_source_evidence_gate` | `included` | `Treat shape/domain/ACT-ready states as usable only if the latest post-save artifact matches the current .fdb path, is newer than the blocked probe timestamp, and the probe actually ran.` |
| `next_gate` | `manual_caeses_save` | `pass` | `Save the same current branch after creating a separate stationary \|02_solid\|gearcase_final/gearcase_wall smooth nose cone that covers the flat hub face and center bore; run the wait-for-save helper C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru` |
| `geometry_contract` | `smooth_stationary_nose_cone` | `required_before_probe` | `Reject bare flat hub, open center-bore water bypass, rotating hub cap, and diagnostic \|02_solid\|hub or \|02_solid\|final exports.` |
| `geometry_contract` | `required_object_and_wall` | `required_before_probe` | `Object-path and wall-label gates must find these exact identities before ACT, mesh, Fluent, DOE, or RSO release.` |
| `geometry_contract` | `center_bore_closure_probe` | `required_by_shape_gate` | `Shape gate must prove the root-end bore/flat-face closure before domain meshing.` |
| `shape_evidence` | `smooth_nose_radius_profile` | `required_for_ready_state` | `A status ready state must come from the current saved .fdb and must prove a smooth, non-lumpy nose profile before domain, ACT, mesh, Fluent, DOE, or RSO release.` |
| `shape_evidence` | `intended_profile_envelope` | `required_for_ready_state` | `A status ready state must prove the exported smooth nose cone matches the intended outboard gearcase envelope before domain, ACT, mesh, Fluent, DOE, or RSO release.` |
| `domain_evidence` | `separated_gearcase_load_accounting` | `required_for_act_ready_state` | `A domain-ready status must prove gearcase_wall is a stationary installed-load surface, separated from prop-only coefficient and shaft-torque surfaces.` |
| `next_gate` | `stationary_domain_gate` | `pass` | `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru` |
| `next_gate` | `workbench_act_continuation` | `pass` | `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-act-continuation.ps1 -RunId caeses44_current_branch_postgearcase_act_20260531_001 -PassThru` |
| `next_gate` | `installed_act_no_solve_readback_dp_replay` | `pass` | `Treat P1-P13 readback and no-solve DP replay as the final ANSYS parameter-mechanics proof before meshing.` |
| `next_gate` | `mesh_fluent_preflight` | `blocked_hub_bore_topology` | `C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-mesh-fluent-preflight-gate.py` |
| `next_gate` | `fluent_meshing_installed_step` | `blocked_hub_bore_topology` | `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-step-smoke.ps1 -CandidateRemoteDir 'C:\Users\ohara\codex_cse_runs\caeses_installed_domain_inputs\current_branch_postgearcase_domain_20260601_104630' -StepFileName 'caeses44_15x23p_openwater_domain.step' -AttemptVolumeMesh -AddBoundaryLayers -BoundaryLayerZoneMode rotating-noninterface -ElementCount 3423886 -MaxProcessorCount 12 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_domain_mesh_bl_20260601_001 -PassThru` |
| `next_gate` | `fluent_mrf_initializer` | `blocked_hub_bore_topology` | `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_installed_domain_mesh_bl_20260601_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 3423886 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 7200 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_20260601_001 -PassThru` |
| `next_gate` | `manual_caeses_hub_bore_repair` | `current` | `Follow the GUI checklist to repair the current CAESES .fdb so gearcase_final/gearcase_wall plugs the central hub bore before any more MRF convergence.` |
| `topology_gate` | `rotating_wall_hub_bore` | `CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR` | `No baseline convergence or DOE/RSO while a large unclassified hub-bore/internal rotating wall remains.` |
| `next_gate` | `mrf_outlet_domain_diagnostic` | `blocked_hub_bore_topology` | `C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-outlet-domain-diagnostic.py` |
| `next_gate` | `prop_wall_selection_area_audit` | `superseded_by_selector_patch_mrf_initializer` | `Use the MRF initializer physics gate; the selector-patched 100-iteration run already consumed this audit.` |
| `guard` | `solver_doe_rso` | `blocked` | `Do not run solver DOE/RSO from this status gate.` |

## Geometry Contract

Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.

Required object path: `|02_solid|gearcase_final`.

Required wall identity: `gearcase_wall`.

Center-bore closure probe radius: `25.7175 mm`.

Ready-state evidence also requires `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, and separated `gearcase_wall` load accounting from the current saved `.fdb` before ACT, mesh, Fluent, DOE, or RSO release.

After installed ACT no-solve readback and DP replay pass, the status command may route to Fluent Meshing or the first MRF initializer. It still does not launch Fluent itself, and MRF remains gated by clean propeller blade/hub wall reporting, mesh quality, and setup-audit evidence.


## Industry-Standard Sanity Check

This is a routing gate only. It preserves the industry-standard split between geometry proof, no-solve ANSYS parameter regeneration, Fluent Meshing, solver validation, and final DOE/RSO optimization. The status command never launches CAESES, Workbench, Fluent, or RSO. A hub-bore topology block or failed first-order MRF physics gate routes to repair/diagnostics instead of second-order continuation.
