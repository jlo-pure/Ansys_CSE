# CAESES 4.4 Current Branch Blade-Wall Isolation Gate - 2026-06-01

## Decision
Block the current branch from baseline/DOE. The high prop-coefficient load after the 125-to-150 continuation is on cleaned blade surface `rotating_fluid-solid:1-stationary_fluid-solid_168`, while surface `rotating_fluid-solid:1-stationary_fluid-solid_169` and the stationary gearcase create a separate broad installed-wall accounting contamination that already exists at the 125 checkpoint.

## Industry-Standard Check
A defensible open-water propeller CFD model should expose only intended wetted external geometry to the fluid domain and force reports. Internal hub-bore/cap surfaces, arbitrary pressure-reference-sensitive open surfaces, and non-physical installed-wall cancellations should be removed or intentionally isolated before convergence or DOE/RSO.

## Tooling Patch
Patched `C:\AI_projects\Ansys_CSE\tools\run-openprop-axial-pressure-force-audit.py` to add local/global pressure-reference-subtracted force columns:

- `pressureForceXDemeanedLocalScaledN`
- `pressureForceXDemeanedGlobalScaledN`
- `pressureForceXLocalReferenceOffsetN`
- `pressureForceXGlobalReferenceOffsetN`

Verification: Python AST OK, and `test-openprop-regression.ps1` passed 137/137.

## Main Findings
| group | metric | it125 | it150 | note |
| --- | --- | ---: | ---: | --- |
| surface_168_blade | pressureFxScaledN | 12416.2 | -69855.7 | coefficient-relevant blade wall flips from mild positive to strong negative pressure Fx |
| surface_168_blade | pressureFxDemeanedLocalN | -1379.8 | -81472.0 | high-load blade force survives pressure-reference demeaning |
| surface_169_inner_hub_bore_candidate | pressureFxScaledN | -317693.8 | -275316.4 | large non-coefficient rotating-domain wall inside hub radius; likely exposed bore/internal hub surface |
| gearcase_wall | pressureFxScaledN | 309192.3 | 234974.1 | large opposing installed-wall contribution; broad full-system accounting is contaminated |
| blade_root_0p30_0p50R | pressureFxDemeanedLocalN | -2051.4 | -20236.9 | root band becomes strongly negative |
| blade_mid_0p50_0p80R | pressureFxDemeanedLocalN | -4760.2 | -56453.6 | dominant high-load blade band |
| blade_0p80_0p90R | pressureFxDemeanedLocalN | 1982.9 | -9066.9 | outer blade also turns negative |
| blade_tip_0p90_1p02R | pressureFxDemeanedLocalN | 3588.2 | 4390.8 | tip is not the high-load source |

## Interpretation
The blade surface is not just suffering a constant pressure-reference offset. At 125, demeaning the blade pressure nearly collapses the apparent blade pressure Fx (`12416 N` to `-1380 N`). At 150, demeaning does not collapse the force (`-69856 N` to `-81472 N`). The high-load state therefore contains a real solver-field pressure split across blade surface 168, concentrated mainly from 0.30R to 0.80R.

Separately, surface 169 is a large rotating-domain wall inside the hub radius (`r=0.02221` to `0.05560 m`, `x=-0.06344` to `0.05080 m`). It is not part of the cleaned coefficient surfaces, but it is present in the rotating-domain wall list and carries about `-276 kN` to `-318 kN` pressure Fx. This is consistent with an exposed hub bore/internal hub cap or similar non-target wetted surface. The gearcase wall contributes the opposite sign, which means broad full-system force accounting is contaminated even before the coefficient load jump.

## Source Artifacts
- No-radial-equilibrium high-load checkpoint: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_radialeq_off_restart125_to150_checkpoint_20260601_001`
- Combined it125 surface isolation: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_it125_bladewall_isolation_match_20260601_001`
- Combined it150 surface isolation: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_radialeqoff_it150_bladewall_isolation_20260601_001`
- Blade-only it125 demean audit: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_it125_blade168_demean_audit_20260601_001`
- Blade-only it150 demean audit: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_it150_blade168_demean_audit_20260601_001`
- Detail CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_BLADEWALL_ISOLATION_GATE_20260601.csv`
- Machine-readable summary: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_BLADEWALL_ISOLATION_GATE_20260601.json`

## Next Gate
Repair the CAESES/fluid-domain topology around the hub bore and stationary nosecone, then re-export STEP and remesh. The next mesh gate should require that no sizable rotating-domain wall like surface 169 remains inside the hub radius and that installed gearcase/nosecone surfaces are excluded from prop coefficients and shaft torque before another baseline continuation.
