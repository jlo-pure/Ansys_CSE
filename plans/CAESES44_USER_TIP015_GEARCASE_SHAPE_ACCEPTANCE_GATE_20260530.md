# CAESES44 User TIP0.15 Gearcase Shape Acceptance Gate - 2026-05-30

Status: `SHAPE_GATE_BLOCKED_NO_DEDICATED_GEARCASE_EXPORT`

## Decision

No dedicated stationary gearcase/nose-cone object has been exported; do not mesh a hub or full-prop diagnostic fallback.

## Purpose

This gate turns the smooth hub/nose-cone discussion into an enforceable geometry contract for the outboard-condition branch. It accepts only a dedicated stationary axisymmetric outboard gearcase/nose-cone fairing export, preferably `|02_solid|gearcase_final`, rejects diagnostic `|02_solid|hub` or `|02_solid|final` exports, and rejects a skinny shaft bullet that does not cover the hub-radius connection or the flat hub face and center bore.

## Model Fidelity

Fidelity class: `axisymmetric_outboard_nose_cap`.

This branch emulates the smooth outboard gearcase nose at the propeller hub. It does not yet model the complete lower-unit/skeg, anti-ventilation plate, exhaust flow, or shaft leakage. Those are future installed-system branches after the axisymmetric fairing passes geometry, mesh, MRF, separated-reporting, and validation gates.

## Industry-Standard Sanity Check

ITTC open-water guidance defines propeller `KT`, `KQ`, and `eta0`, calls for a streamlined upstream nose cap/fairing with a smooth gap-free hub connection, records cap size/shape, and separately accounts for axial force from pod/Z-drive-style devices. Kongsberg's cavitation-tunnel open-water description likewise uses a non-rotating smooth transition between upstream shaft and propeller hub. For our installed outboard branch, that supports a separate stationary fairing wall group; it does not support folding the fairing into shaft torque or treating a rounded rotating hub cap as the same physical model.

Source: https://ittc.info/media/11808/75-02-03-021.pdf
Supplemental source: https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/

## Applied Standard Checks

| Check | Source | Gate Use |
|---|---|---|
| `streamlined_upstream_cap` | https://ittc.info/media/11808/75-02-03-021.pdf | Use a streamlined upstream cap/fairing long enough to condition hub inflow, rather than a blunt flat hub face. |
| `smooth_gap_free_hub_connection` | https://ittc.info/media/11808/75-02-03-021.pdf | The fairing-to-hub transition must be smooth and gap-free; the local gate enforces root-end hub-face and bore coverage. |
| `record_cap_size_and_shape` | https://ittc.info/media/11808/75-02-03-021.pdf | Record the nose/fairing size and shape through target dimensions and measured STEP shape metrics. |
| `separate_appendage_force_accounting` | https://ittc.info/media/11808/75-02-03-021.pdf | For pod/Z-drive-style appendages, track axial force separately from prop-only thrust and shaft torque. |
| `non_rotating_smooth_transition` | https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/ | Open-water tunnel practice arranges a non-rotating smooth transition between upstream shaft and propeller hub; model that as stationary gearcase_wall, not a rotating prop wall. |

## Target Shape Contract

| Item | Target |
|---|---:|
| Fidelity class | `axisymmetric_outboard_nose_cap` |
| Prop diameter | `381 mm` |
| Hub diameter | `114.3 mm` |
| Bullet/nose radius | `57.15 mm` |
| Minimum accepted radial envelope | `51.435 mm` |
| Minimum root face / bore coverage radius | `51.435 mm` |
| Center bore at hub-root end | `closed/solid for first water-only CFD branch` |
| Center bore closure probe radius | `25.7175 mm` |
| Nose length | `142.875 mm` |
| Tip radius | `5 mm` |
| Accepted finite nose-tip radius window | `1.25..12.5 mm` |
| Maximum reverse radius growth after profile peak | `6.858 mm` |
| Maximum adjacent radius-profile drop | `40.005 mm` |
| Maximum intended-profile envelope error | `17.145 mm` |
| Blend length | `7.5 mm` |

## Checks

| Check | Result |
|---|---:|
| `dedicatedGearcaseObjectFound` | `FAIL` |
| `objectPathIsProduction` | `FAIL` |
| `stepExists` | `FAIL` |
| `stepNonEmpty` | `FAIL` |
| `domainGateNotFailed` | `PASS` |
| `radiusProfileMostlyTapered` | `PENDING` |
| `radiusProfileNoAbruptKink` | `PENDING` |
| `smoothNoseRadiusProfile` | `PENDING` |
| `radiusProfileMatchesIntendedEnvelope` | `PENDING` |
| `freecadInspectionAvailable` | `PENDING` |

## Next Gate

When this gate reaches `SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE`, run `tools\invoke-caeses44-gearcase-domain-gate.ps1` and require a recovered `gearcase_wall` before any Fluent mesh, signed MRF, DOE, or RSO run. A direct CAESES `revSurface` export that imports only as faces/shells must stay rejected until converted to a real BRep/body. A fairing with a lumpy, reverse-growing, or abrupt radius profile, or large deviation from the intended smooth nose envelope must stay rejected even if its bounding box looks acceptable.
