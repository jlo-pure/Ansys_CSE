# CAESES 4.4 Tip015 Current ACT Bridge Retry

Date: 2026-05-29

## Target

Current CAESES geometry baseline:

- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Target prop: 15 in diameter, 23 in nominal pitch at 0.7R, 3 blades, 4.5 in hub
- Current confirmed geometry controls:
  - `RADIUS=190.5`
  - `NOB=3`
  - `RADIUS_HUB_NORMALIZED=0.30`
  - `PITCH_DELTA=0.47855286751601`
  - `SKEW_TIP=0.30`
  - `RAKE_TIP=0.15`
  - `TIP_PARAMETER=0.15`
  - `TIP_SMOOTHING=0.20`

## Tool Update

Updated helper defaults so the next Workbench bridge does not silently fall back to the older `TIP_PARAMETER=0.05` / `TIP_SMOOTHING=0.15` state:

- `tools\invoke-caeses44-act-prep.ps1`
- `tools\invoke-caeses44-workbench-native-act-bridge-prep.ps1`
- `tools\caeses44-propeller-ansys-act.fsc`

Both PowerShell helper scripts parse successfully after the edit.

## Attempt

Command intent:

```powershell
.\tools\invoke-caeses44-act-prep.ps1 `
  -SourceFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb' `
  -TargetProjectRoot 'C:\ansys_projects\caeses44_tip015_current_act_prep_20260529_001' `
  -RunId 'caeses44_tip015_current_act_prep_20260529_001' `
  -TipParameter '0.15' `
  -TipSmoothing '0.20' `
  -TipSmoothingUpper '0.20' `
  -TimeoutSec 300 `
  -PassThru
```

Local evidence folder:

- `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip015_current_act_prep_20260529_001`

Remote target folder:

- `C:\ansys_projects\caeses44_tip015_current_act_prep_20260529_001`

Generated before CAESES startup failed:

- `propeller.fdb`
- `caeses44_15x23p_native_act_prep_apply.fsc`
- `caeses44_15x23p_native_act_bridge.fsc`

Missing because CAESES did not start:

- `propeller_final.sat`
- `propeller_final.step`

## Failure Mode

This was a CAESES instance-limit/license startup block, not a geometry or FSC command failure.

CAESES stdout:

```text
InstanceCounter: add current: not successful, max reached : 2 max: 2
Maximum number of simultaneously instances reached.
Allowed to run 2 instances.
```

Process audit on the CFD PC showed no visible `CAESES.exe` / `CAESES_crt.exe`, but did show two hidden Workbench process groups:

- `RunWB2.exe` PID `15048` -> `AnsysFWW.exe` PID `17044` -> `AnsysWBU.exe` PID `15060`, plus `ansyscl.exe`
- `RunWB2.exe` PID `19032` -> `AnsysFWW.exe` PID `18596`, plus `ansyscl.exe`

Do not kill these automatically; they may include the user's manual Workbench session. Ask before ending either group.

## Next Gate

After the user confirms the hidden Workbench groups can be closed, retry with a new target root such as:

- `C:\ansys_projects\caeses44_tip015_current_act_prep_20260529_002`

Then create the Workbench ACT bridge from the generated current FSC and verify that Workbench exposes:

- `TIP_PARAMETER=0.15`
- `TIP_SMOOTHING=0.20`
- `PITCH_DELTA=0.47855286751601`
- `RAKE_TIP=0.15`

Industry-standard CFD gate remains unchanged: do not proceed to DOE/RSO until the ANSYS geometry handoff preserves blade/hub wall identity well enough to report blade-only thrust and shaft torque separately from hub/body forces.
