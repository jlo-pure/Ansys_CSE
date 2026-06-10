# CAESES 4.4 15x23P Native ACT-Prep Project - 2026-05-29

## Status

Pass for CAESES-native parameter preparation. The follow-on Workbench `RAKE_TIP` regeneration proof also passed and is recorded in:

```text
C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_WORKBENCH_RAKE_REGEN_PROOF_20260529.md
```

The current CAESES-native propeller model was copied into an ACT-prep project and the native knobs were promoted with CAESES 4.4 commands, not by direct database editing.

Open this file in CAESES to inspect the prepared model:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\propeller.fdb
```

Local mirror/evidence:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_20260529_001
```

## Generated Files

Remote project:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\propeller.fdb
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\caeses44_15x23p_native_act_bridge.fsc
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\caeses44_15x23p_native_act_prep_apply.fsc
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\propeller\manual_results\baseline\input\propeller_final.sat
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\propeller\manual_results\baseline\input\propeller_final.step
```

Local mirror:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_20260529_001\propeller.fdb
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_20260529_001\caeses44_15x23p_native_act_bridge.fsc
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_20260529_001\propeller_final.sat
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_20260529_001\propeller_final.step
```

Tool added:

```text
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-act-prep.ps1
```

## Native Design Variables

Reopen verification:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_native_act_prep_reopen_verify_20260529_001
```

| Parameter | Baseline | Lower | Upper | CAESES readback |
|---|---:|---:|---:|---|
| `CAMBER_VALUE` | `0.03` | `0.02` | `0.04` | design variable |
| `CHORD_AT_HUB` | `0.32` | `0.28` | `0.38` | design variable |
| `PITCH_DELTA` | `0.47855286751601` | `0.45855` | `0.49855` | design variable |
| `SKEW_TIP` | `0.30` | `0.20` | `0.40` | design variable |
| `RAKE_TIP` | `0.15` | `0.10` | `0.22` | design variable |
| `TIP_SMOOTHING` | `0.15` | `0.10` | `0.15` | design variable |

Fixed for this baseline:

| Parameter | Value | CAESES readback |
|---|---:|---|
| `RADIUS` | `190.5` | fixed, not design variable |
| `NOB` | `3` | fixed, not design variable |
| `RADIUS_HUB_NORMALIZED` | `0.30` | fixed, not design variable |
| `TIP_PARAMETER` | `0.05` | fixed, not design variable |

Command discovery confirmed these CAESES 4.4 methods are valid on `FParameter` objects:

```text
setIsDesignVariable(true)
isDesignVariable()
setLowerBound(value)
setUpperBound(value)
getLowerBound()
getUpperBound()
```

Do not use the low-level SQLite `DESIGNVARIABLES` table count as the acceptance gate. After CAESES writes design-variable flags, direct CAESES command readback is the authoritative check.

## Geometry Gate

The ACT-prep STEP has the same topology signature as the current accepted native branch:

```text
C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_ACT_PREP_TOPOLOGY_20260529.csv
C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_ACT_PREP_TOPOLOGY_20260529.json
```

| Case | Valid | Solids | Faces | Edges | `xMax` mm | min edge mm | edges `<0.1 mm` | min tip face mm2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `act_prep` | yes | `1` | `27` | `61` | `189.023695` | `0.0` | `3` | `66.9796` |

This is not a finite-tip repair. It is a parameter-prepared version of the current CFD-capable branch.

## Industry-Standard Check

This step matches the CAESES/ANSYS integration workflow documented in the local CAESES help:

1. Build and verify the parametric CAESES model.
2. Mark the intended native parameters as design variables with bounds.
3. Use SAT export for the Workbench ACT geometry/named-selection bridge.
4. Keep STEP export available for the direct Fluent/open-water CFD route.
5. Prove one Workbench design-point update changes CAESES geometry before starting DOE/RSO.

The next Workbench proof should use `RAKE_TIP` first because it is visually obvious and was requested by the user. Do not start CFD DOE/RSO from this project until the baseline MRF load issue is resolved.

## Next Gate

Use the current native Workbench bridge for mechanics checks:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj
```

Do not start CFD DOE/RSO from this project until the Fluent baseline load anomaly is resolved.
