# CAESES44 Current Branch Mesh/Fluent Preflight Gate - 2026-05-31

Status: `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS`

## Decision

Mesh and Fluent MRF launch preflight passes for the current installed nose-cap branch; prop-wall reporting is clean for the next converged baseline gate.

## Scope

This gate protects the current CAESES 4.4 installed nose-cap branch before any PyFluent Meshing or MRF launch. It requires accepted geometry evidence from the current `.fdb` path with a timestamp newer than the blocked probe, plus a passed shape gate proving a solid body, root coverage, center-bore closure, smooth radius profile, and intended profile-envelope match. It does not run CAESES, Workbench, Fluent, DesignXplorer, optiSLang, or RSO.

## Checks

| Check | Result |
|---|---:|
| `sourceBranchCurrent` | `PASS` |
| `sourceProjectMatchesExpected` | `PASS` |
| `sourceTimestampNewerThanBlockedProbe` | `PASS` |
| `postSaveProbeActuallyRan` | `PASS` |
| `currentSourceEvidenceFresh` | `PASS` |
| `geometryDomainStatusRaw` | `PASS` |
| `shapeGateReadyForDomain` | `PASS` |
| `shapeCenterBoreClosurePass` | `PASS` |
| `shapeRootCoveragePass` | `PASS` |
| `shapeSmoothRadiusProfilePass` | `PASS` |
| `shapeIntendedProfileEnvelopePass` | `PASS` |
| `shapeSolidBodyPass` | `PASS` |
| `acceptedGeometryDomain` | `PASS` |
| `modelFidelityAxisymmetricNoseCap` | `PASS` |
| `modelFidelityNotFullLowerUnit` | `PASS` |
| `domainWallGroupsSeparated` | `PASS` |
| `gearcaseWallSeparatedFromPropWalls` | `PASS` |
| `workbenchActContinuationPass` | `PASS` |
| `combinedInstalledStepExists` | `PASS` |
| `actNoSolveReadbackP1P13` | `PASS` |
| `actNoSolveDpReplayP1P13` | `PASS` |
| `preparedOpenwaterFluidDomainStepImported` | `PASS` |
| `meshFluidOnlyDomainPass` | `PASS` |
| `meshGearcaseSolidZoneAbsent` | `PASS` |
| `rawCombinedInstalledSolidStepAttempted` | `FAIL` |
| `meshBoundaryLayerScopePass` | `PASS` |
| `meshOrthogonalQualityPass` | `PASS` |
| `meshCellZoneCountPass` | `PASS` |
| `meshStairStepReviewPass` | `PASS` |
| `readyForMesh` | `PASS` |
| `meshGatePass` | `PASS` |
| `meshWallLabelSeparationPass` | `PASS` |
| `readyForFluentMrf` | `PASS` |
| `mrfPropWallSelectionNamed` | `PASS` |
| `mrfPropWallSelectionRepaired` | `FAIL` |
| `mrfPropWallReportingClean` | `PASS` |
| `installedMrfReportingPass` | `PASS` |

## Wrapper Behavior

- `tools\invoke-openprop-pyfluent-step-smoke.ps1` now requires this gate to report current-source evidence, `radiusProfileMatchesIntendedEnvelope`, and `readyForMesh=true`.
- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1` requires this gate to report current-source evidence, `radiusProfileMatchesIntendedEnvelope`, and `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` for convergence runs.
- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -AllowMrfLabelRepairAudit` is limited to zero-iteration setup audits with `-SplitPropWallHubRegister`, `-FastScreeningReports`, and `-SkipCaseDataWrite`.
- `-AllowUngatedLegacyPropRun` is an explicit escape hatch for old prop-only branches only.

## Industry-Standard Sanity Check

For the first installed branch, the smooth hub nose cone is a stationary axisymmetric outboard nose-cap body, not a full lower unit. Industry-standard CFD staging meshes the Boolean-prepared fluid domains only, using the installed solids as cutters rather than meshed load-report solids; geometry/domain acceptance, no-solve parameter readback, mesh wall-label/y+ evidence, clean prop-wall reporting, converged MRF reporting, and optimization release remain separate gates.

## Mesh Input Decision

- Mesh input strategy: `prepared_openwater_fluid_domain_step`
- Prepared fluid-domain STEP: `C:\Users\ohara\codex_cse_runs\caeses_installed_domain_inputs\current_branch_large_domain_roundtip_fluidonly_20260603_001\caeses44_15x23p_openwater_domain.step`
- Surface original zones: `stationary_fluid-solid, rotating_fluid-solid`
- Raw combined installed STEP role: `act_and_geometry_export_proof_only_not_production_volume_mesh_input`
