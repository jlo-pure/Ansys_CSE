# CAESES44 Current Branch Nose-Cone Geometry Spec - 2026-05-31

Status: `CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE`

## Current Branch

- Source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current status: `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE`
- Current source evidence fresh: `False`
- Required object: `|02_solid|gearcase_final`
- Required wall: `gearcase_wall`

## Geometry Intent

Create a smooth stationary outboard gearcase-emulating nose cone/bullet at the hub. It should cover the flat hub face and center bore for the first water-only CFD branch. It is not a rotating hub cap and not a complete lower-unit/skeg/exhaust model.

## Target Dimensions

| Name | Value | Unit |
|---|---:|---|
| `DIAMETER` | `381` | `mm` |
| `HUB_DIAMETER` | `114.3` | `mm` |
| `GEARCASE_BULLET_RADIUS` | `57.15` | `mm` |
| `GEARCASE_NOSE_LENGTH` | `142.875` | `mm` |
| `GEARCASE_TIP_RADIUS` | `5` | `mm` |
| `GEARCASE_BLEND_LENGTH` | `7.5` | `mm` |
| `MIN_AXIAL_SPAN` | `107.15625` | `mm` |
| `MIN_GEARCASE_RADIUS` | `51.435` | `mm` |
| `MIN_ROOT_FACE_COVERAGE_RADIUS` | `51.435` | `mm` |
| `HUB_BORE_PROBE_RADIUS` | `25.7175` | `mm` |
| `MIN_NOSE_TIP_RADIUS` | `1.25` | `mm` |
| `MAX_NOSE_TIP_RADIUS` | `12.5` | `mm` |
| `MAX_PROFILE_REVERSE_GROWTH` | `6.858` | `mm` |
| `MAX_PROFILE_ADJACENT_DROP` | `40.005` | `mm` |
| `MAX_GEARCASE_RADIUS` | `71.4375` | `mm` |
| `MAX_CENTER_OFFSET` | `2` | `mm` |

## CAESES Parameters To Preserve

| Name | Value |
|---|---:|
| `RADIUS` | `190.5` |
| `RADIUS_HUB_NORMALIZED` | `0.3` |
| `NOB` | `3` |
| `TIP_PARAMETER` | `0.15` |
| `TIP_SMOOTHING` | `0.15` |
| `PITCH_DELTA` | `0.47855286751601` |
| `SKEW_TIP` | `0.30` |
| `RAKE_TIP` | `0.15` |
| `CHORD_AT_HUB` | `0.32` |
| `CAMBER_VALUE` | `0.03` |

## Acceptance Rules

- Expose the production object as exactly `|02_solid|gearcase_final`.
- Assign the stationary wall identity `gearcase_wall`.
- Cover or close the hub center bore for this first water-only branch.
- Pass the radius-profile smoothness gate: no lumpy/reverse-growing profile after the shoulder and no abrupt radius kink.
- Keep `gearcase_wall` out of prop-only KT/KQ/eta and shaft torque.
- Report `gearcase_wall` axial force separately as installed-system load.
- Do not run Workbench ACT, Meshing, Fluent, DOE, or RSO until the fresh current-source geometry/domain gate passes.

## Industry Decision

Use a smooth stationary outboard-style nose cone/bullet to remove the flat hub-face/open-bore flow artifact, but keep it as a separate gearcase_wall body. This follows open-water test practice of a smooth non-rotating upstream hub transition and keeps appendage/fairing loads separate from prop-only KT/KQ/eta and shaft torque.
