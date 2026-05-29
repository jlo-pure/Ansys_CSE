# CAESES 4.4 15x23p Object Export Audit

Generated UTC: 2026-05-27T09:35:45.169073+00:00

## Verdict

CAESES can export the full final 15x23p prop, the hub object, and a single normalized blade object. This is useful evidence for repairing wall identity, but it is not enough for CFD by itself because Fluent still needs stable blade and hub wall labels on the final mesh-readable geometry.

## Key Diagnostics

- successfulExportObjects: `|02_solid|final, |02_solid|hub, |01_blade|blade`
- failedExportObjects: `|02_solid|periodic_BRep, |01_blade|blade_all, |01_blade|blade_scaled, |01_blade|blade_with_TE, |01_blade|surface, |01_blade|propellertip`
- finalSatRMaxMm: `190.79281536392952`
- targetRadiusMm: `190.5`
- hubSeparatelyExportable: `True`
- bladeSeparatelyExportable: `True`
- bladeAppearsNormalized: `True`
- readyForMrfSmoke: `False`

## Object Results

| Object | Status | SAT count | Bytes | Bodies | Faces | Colors | rMax | Decision |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| \|02_solid\|final | PASS | 1 | 2880944 | 1 | 27 | 160.220.50=12; 169.169.169=3; 192.192.192=13 | 190.79281536392952 | Full 15x23p final prop SAT; still lacks preserved Fluent wall labels. |
| \|02_solid\|hub | INFO | 1 | 24370 | 4 | 6 | 169.169.169=4; 192.192.192=4 | 94.61643869171291 | Hub is separately exportable and may be useful for multipart wall identity repair. |
| \|02_solid\|periodic_BRep | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |
| \|01_blade\|blade | INFO | 1 | 286889 | 1 | 1 | 192.192.192=2 | 1.0046228368468013 | Single blade surface is exportable but appears normalized, not the finished full-scale blade assembly. |
| \|01_blade\|blade_all | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |
| \|01_blade\|blade_scaled | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |
| \|01_blade\|blade_with_TE | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |
| \|01_blade\|surface | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |
| \|01_blade\|propellertip | FAIL | 0 |  |  |  |  |  | Object path did not resolve or produced no SAT. |

## Industry-Standard Check

The CFD handoff should keep geometric regeneration, named wall identity, and mesh controls coupled. The final full-scale prop SAT is the dimensional baseline, but the next gate remains wall-label preservation. Do not proceed to MRF, sliding mesh, DOE, or RSO until the imported geometry exposes stable blade and hub partitions for wall functions, local sizing, and force/torque reports.

## Source Artifacts

- Object export summary: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_object_export_probe_20260527_0228\object_export_probe_summary.json`
- Full final SAT: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_object_export_probe_20260527_0228\02_solid_final\02_solid_final.sat`
- Hub SAT: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_object_export_probe_20260527_0228\02_solid_hub\02_solid_hub.sat`
- Blade SAT: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_object_export_probe_20260527_0228\01_blade_blade\01_blade_blade.sat`
- Wall-label audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SAT_WALL_LABEL_AUDIT_20260527.md`
