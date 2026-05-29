# CAESES 15x23p Generic-Blade Tip Smoothing Probe

Date: 2026-05-28

## Status

- Status: **REJECTED_GENERIC_BLADE_KNOBS_NATIVE_TIP_CONTROL_REMAINS**
- Source geometry: `C:\caeses\propeller.fdb` copied per case on the CFD host
- Local run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_generic_blade_tip_smoothing_probe_20260528_001`
- Topology audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GENERIC_BLADE_TIP_SMOOTHING_TOPOLOGY_AUDIT_20260528.csv`
- Target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.30`, `PITCH_DELTA=0.225918`, `SKEW_TIP=0.30`, `TIP_PARAMETER=0.05`

## Purpose

The CAESES GUI and decoded feature evidence suggested there may be a native generic-blade tip smoothing setting beyond the already known `|02_solid|tip|TIP_PARAMETER`. This probe tested copy-only headless commands against exported STEP topology before modifying the user-facing `.fdb`.

## Commands Tested

| Case | CAESES command(s) | STEP export | Topology decision |
|---|---|---:|---|
| `baseline` | none | Pass | Baseline singular tip remains |
| `dense_true` | `|01_blade|blade.setdensehubtip(true)` | Pass | No topology change |
| `dense_false` | `|01_blade|blade.setdensehubtip(false)` | Pass | No topology change |
| `radiusatbegin_true` | `|01_blade|blade.setradiusatbegin(true)` | Pass | No topology change |
| `radiusatbegin_false` | `|01_blade|blade.setradiusatbegin(false)` | Pass | No topology change |
| `dense_true_radiusatbegin_false` | dense hub/tip plus radius-at-begin false | Pass | No topology change |
| `blade_r098` | `|01_blade|blade.setradius(0.98)` | Pass | Short-edge count unchanged |
| `blade_r098_dense_true` | radius 0.98 plus dense hub/tip | Pass | Short-edge count unchanged |
| `blade_r095` | `|01_blade|blade.setradius(0.95)` | Pass | Short-edge count worsened |
| `blade_r095_dense_true` | radius 0.95 plus dense hub/tip | Pass | Short-edge count worsened |

## Evidence

All cases exported valid STEP solids. The accepted geometry envelope gate requires preserving the full propeller radius while removing the zero/near-zero tip edges.

| Case family | Faces / edges | xMax mm | Edges < 0.1 mm | Result |
|---|---:|---:|---:|---|
| Baseline / dense hub-tip / radius-at-begin | `27 / 61` | `188.9575` | `3` | Rejected: no improvement |
| `setradius(0.98)` | `27 / 61` | `192.1947` | `3` | Rejected: no improvement |
| `setradius(0.95)` | `30 / 67` | `193.6019` | `6` | Rejected: worsens short edges |

The `setdensehubtip(...)` and `setradiusatbegin(...)` commands are accepted by CAESES 4.4, but on this propeller sample they do not alter the exported tip topology. The earlier `TIP_PARAMETER` gate remains separate: it is accessible and can affect meshing, but `TIP_PARAMETER=0.100` failed the short real-operating-point MRF sanity check and is not a DOE/RSO design variable.

## Industry-Standard Decision

Do not promote `setdensehubtip`, `setradiusatbegin`, or generic-blade `setradius` to Workbench/DesignXplorer parameters. The proper gate for propeller CFD is not visual smoothness alone; a source change must preserve the full propeller envelope, remove sub-0.1 mm singular/sliver tip edges, mesh robustly, and produce a local physical MRF response. These commands fail the topology stage, so they stop before Fluent.

Follow-up evidence in `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_TIP_CONTROL_DEEP_DIVE_20260528.md` found the native CAESES tip control: `|02_solid|tip|TIP_PARAMETER`, which drives `blade_scaled.setvdomain([0, 1 - TIP_PARAMETER])`. That control changes the source blade trim and the visual tip, but the stock project-local `propellertip` still creates a singular terminal point. Do not treat this older probe as proof that CAESES cannot do the repair natively; it only rejects these simple `FGenericBlade` commands as the repair knob.

The next valid path is a CAESES Feature Definition Editor change to `Feature Definitions > propellertip`, keeping `TIP_PARAMETER` as the high-level trim/length knob, followed by topology, mesh, and real-op MRF gates. Use Ansys Discovery/SpaceClaim repair only as a fallback after the CAESES-native feature path is exhausted.
