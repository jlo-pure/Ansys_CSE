# CAESES 4.4 15x23p Parameter Regeneration Proof

## Scope

This proof checks the current CAESES 4.4 propeller template as a parametric geometry source for the user's 15 in diameter, 23 pitch, 3-blade, 4.5 in hub target. It is a geometry-regeneration gate, not a CFD validation gate.

## Runs

| Case | Run directory | PITCH_DELTA | SAT bytes | Radial max mm | Color attrs |
| --- | --- | ---: | ---: | ---: | ---: |
| base_15x23p | `caeses_runs\caeses44_propeller_15x23p_regen_base_20260527_015824` | `0.225918` | `2880944` | `190.792815` | `28` |
| pitch_variant_plus_0p02 | `caeses_runs\caeses44_propeller_15x23p_regen_pitch_variant_20260527_015824` | `0.245918` | `2775470` | `190.791641` | `28` |

## Findings

- Both CAESES headless exports succeeded on the CFD host.
- The pitch variant changed SAT size, SHA256 hash, and point-like coordinate count.
- Outer radius stayed effectively fixed: baseline `190.7928 mm`, variant `190.7916 mm`, target anchor `190.5 mm`.
- The small `0.2928 mm` radius overshoot is consistent with the earlier SAT coordinate proof and should be treated as surface/fillet/control-point tolerance at this gate, not a failed 15 in diameter anchor.
- ACIS color attributes remained present in both SAT files, which keeps the CAESES-to-ANSYS named-selection route viable.

## Industry Gate

The Workbench-side version of this pitch proof is now recorded in `plans\CAESES44_15X23P_WORKBENCH_PITCH_REGEN_PROOF_20260527.md`. The next standard gate is to preserve or create explicit blade and hub wall partitions/named selections through the ANSYS geometry and meshing path. CFD meshing, DOE, and RSO should wait until that wall-label handoff is proven.

Machine-readable evidence:

- `plans\CAESES44_15X23P_PARAMETER_REGEN_PROOF_20260527.json`
- `plans\CAESES44_15X23P_PARAMETER_REGEN_PROOF_20260527.csv`
