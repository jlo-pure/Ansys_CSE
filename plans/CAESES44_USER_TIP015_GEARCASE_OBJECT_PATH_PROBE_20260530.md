# CAESES44 User TIP0.15 Gearcase Object-Path Probe - 2026-05-30

Status: `GEARCASE_OBJECT_PATH_PROBE_READY_NOT_RUN`

## Purpose

The next CAESES-native geometry branch should replace the isolated flat hub face with a smooth outboard-style stationary gearcase/nose-cone fairing. Before the ANSYS domain gate can use that body, the exact CAESES object path must be proven by batch export rather than guessed from the GUI tree.

`tools/invoke-caeses44-object-path-probe.ps1` is a non-GUI batch helper for that step. It copies the CAESES `.fdb` to a temporary remote run folder, opens it with `CAESES_crt.exe`, tests an ordered list of candidate object paths, exports any path that resolves to a STEP or SAT file, and copies successful exports back under `caeses_runs/<run_id>/exports`.

The helper does not rely only on `|02_solid|final.getSuppliers(true)`. That dependency tree can miss a separate stationary `|02_solid|gearcase_final` object because it should not be a supplier of the rotating propeller. After the inventory pass, unresolved dedicated gearcase/nose-cone candidates are tested in isolated direct-export scripts. Missing direct candidates are expected to produce command-control errors; those are recorded as expected missing-candidate evidence rather than promoted to production geometry. `|02_solid|hub` and `|02_solid|final` remain diagnostic fallbacks only.

## Default Candidate Paths

The default ordered probe list is:

1. `|02_solid|gearcase_final`
2. `|02_solid|gearcase|gearcase_final`
3. `|02_solid|gearcase_solid`
4. `|02_solid|gearcase|gearcase_solid`
5. `|02_solid|gearcase`
6. `|02_solid|gearcase|nose_surface`
7. `|02_solid|nosecone`
8. `|02_solid|nose_cone`
9. `|02_solid|hub|gearcase`
10. `|02_solid|hub|nosecone`
11. `|02_solid|hub`
12. `|02_solid|final`

The last two are diagnostic fallbacks. `|02_solid|gearcase|nose_surface` is also diagnostic unless the shape gate proves it became a solid body, which is not expected for a direct surface export. The production gearcase/nose-cone path should be a dedicated stationary fairing object, not the rotating full propeller object.

## Intended Command

```powershell
& C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-object-path-probe.ps1 `
  -PropFdbRemotePath "C:\caeses\propeller.fdb" `
  -ExportFormat step `
  -OutputGeometryPrefix "gearcase_object_probe" `
  -RunId "caeses44_tip015_gearcase_object_probe_YYYYMMDD_001"
```

If the smooth gearcase object is known, use a narrower candidate list:

```powershell
& C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-object-path-probe.ps1 `
  -PropFdbRemotePath "C:\caeses\propeller.fdb" `
  -CandidateObjectPath "|02_solid|gearcase_final" `
  -ExportFormat step `
  -OutputGeometryPrefix "gearcase_final"
```

## Pass Criteria

- `object_path_probe_summary.json` has `success=true`.
- `matchingCount` is at least `1`.
- `preferredObjectPath` is a dedicated gearcase/nose-cone object, not `|02_solid|final`, for the production branch.
- `object_path_probe_candidates.csv` points to a non-empty local STEP under the run `exports` folder.
- A separate `|02_solid|gearcase_final` can be found by direct candidate export even if it is not in the rotating propeller supplier tree.
- The selected gearcase STEP is then passed to `tools/invoke-caeses44-gearcase-domain-gate.ps1` with the propeller STEP.

## Industry-Standard Decision

Keep CAESES 4.4 as the geometry master and export a clean CAD body for ANSYS. The gearcase/nose-cone fairing should be stationary, subtracted from the stationary open-water domain, and reported separately from the rotating propeller shaft torque. DOE/RSO remains blocked until the real exported gearcase branch passes domain, wall-zone recovery, mesh, wall-treatment, signed MRF, separated reporting, and reference-data validation gates.
