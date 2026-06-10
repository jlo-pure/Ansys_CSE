# CAESES 4.4 Current Branch Pressure-Frame / Radial-Equilibrium Audit - 2026-06-01

## Decision
Do not continue the current branch as a converged baseline. Outlet radial equilibrium was a real restart-control issue, and it is now patched, but it is not the root cause of the high-load transition.

## Industry-Standard Check
For an external open-water propeller domain, a plain pressure outlet/farfield treatment is the safer default gate than a turbomachinery-style radial-equilibrium pressure distribution. The model should not proceed to DOE/RSO until a no-radial-equilibrium baseline remains stable and the blade-wall pressure loads are physically plausible.

## Code Patch
Patched `C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py` so `set_outlet_pressure()` always writes `radial_equ_pressure_distribution` as either `True` or `False`. Before this, a saved-case restart could preserve radial equilibrium even when the switch was omitted.

Verification: Python AST OK, and `test-openprop-regression.ps1` passed 137/137.

## Result Table
| label | iters | outlet radial eq | mass % | Fx N | Mx N m | expected KT | abs KQ | abs eta | note |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| it125_radial_eq_on | 25 | True | 0.014996 | 3766.71 | 909.70 | -0.279036 | 0.176877 | 0.337238 | accepted checkpoint but still towed/braking by expected thrust sign |
| it175_first_radial_eq_on | 50 | True | 0.227394 | -76052.40 | 6184.03 | 5.633921 | 1.202387 | 1.001645 | rejected high-load continuation |
| it125_restart_radial_eq_off_setup0 | 0 | False | 0.014996 | 3766.71 | 909.70 | -0.279036 | 0.176877 | 0.337238 | patched runner proves restart can disable radial equilibrium |
| it150_radial_eq_off_diag | 25 | False | 0.686013 | -81476.60 | 7500.50 | 6.035743 | 1.458354 | 0.884739 | radial-equilibrium-off diagnostic still jumps to high load |

## Interpretation
The pressure-frame audits confirmed the solver frame is not the immediate fault: absolute velocity formulation, rotating-frame motion, X-axis origin/direction, and requested omega all match the intended setup. The pressure outlet setting needed cleanup, but disabling radial equilibrium from the 125 checkpoint still produced a high-load state within 25 iterations.

The remaining blocker is the blade-wall pressure/load transition. The next diagnostic should isolate cleaned blade surface `rotating_fluid-solid:1-stationary_fluid-solid_168`, hub surface `rotating_fluid-solid:1-stationary_fluid-solid_168:007`, and nearby/suspicious surface `rotating_fluid-solid:1-stationary_fluid-solid_169` plus gearcase-adjacent fragments under the same no-radial-equilibrium setup.

## Source Artifacts
- Pressure-frame it125: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_pressure_frame_it125_20260601_001`
- Pressure-frame it175 first-order: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_pressure_frame_it175_first_20260601_001`
- Radial-equilibrium-off setup0: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_radialeq_off_restart125_setup0_20260601_001`
- Radial-equilibrium-off 25-iteration diagnostic: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_radialeq_off_restart125_to150_diag_20260601_001`
- Detail CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_PRESSURE_FRAME_RADIALEQ_AUDIT_20260601.csv`
- Machine-readable summary: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_PRESSURE_FRAME_RADIALEQ_AUDIT_20260601.json`

## Next Gate
Run a focused blade-wall isolation diagnostic before any further baseline continuation. If the high load follows only surface 168/168:007, focus on blade pressure field and geometry/wake setup. If surface 169 or tiny fragments dominate broad-wall/gearcase accounting, repair the wall partition/reporting labels before any DOE path.
