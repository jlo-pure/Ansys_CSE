# CAESES 4.4 TIP0.15 Smooth Nose-Cone Post-Save Gate Run

Status: `RAN_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT`

Source project:

`C:\caeses\propeller.fdb`

Recovered local evidence:

`C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_tip015_smooth_nosecone_postsave_20260530_004_object_path_probe`

## Result

The current CAESES file does not expose a dedicated stationary gearcase or nose-cone object at the candidate paths we need for the outboard-system CFD branch.

Missing production paths:

- `|02_solid|gearcase_final`
- `|02_solid|gearcase_solid`
- `|02_solid|gearcase`
- `|02_solid|nosecone`
- `|02_solid|nose_cone`
- `|02_solid|hub|gearcase`
- `|02_solid|hub|nosecone`

Only diagnostic fallback exports exist:

- `|02_solid|hub`: `32644` bytes
- `|02_solid|final`: `4575997` bytes

## Tooling Note

CAESES 4.4 batch mode wrote the STEP files and printed `ready`, but the remote PowerShell wrapper stayed open after the local command timed out. I closed only the stale Codex-owned object-path probe wrappers and confirmed there was no CAESES process left running. The recovery collector copied the completed remote output without launching CAESES again.

## Interpretation

If the latest manual edit only smoothed the rotating hub, that is useful for a prop-only branch, but it is not a stationary outboard gearcase/fairing object. It should be reported as rotating prop hub and included or excluded from propeller coefficients deliberately.

For the outboard-condition branch, the next CAESES edit should expose a separate object such as `|02_solid|gearcase_final`. That object should become a stationary `gearcase_wall` in Fluent and should not contribute to shaft torque.

## Industry Decision

Do not pass `|02_solid|hub` or `|02_solid|final` to the stationary gearcase domain gate. DOE/RSO remains blocked until the dedicated object-path export, stationary-domain gate, Fluent wall-zone recovery, mesh/y+, signed-MRF, separated-reporting, and reference-data validation gates pass.
