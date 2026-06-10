# CAESES 4.4 Native Propeller Tip Singular-Tail Probe - 2026-05-29

## Decision

Do not replace the current CFD source geometry with the singular-tail variants.

The variants preserve the full propeller BRep and slightly improve the smallest tip-face area, but they do not remove the three zero-length/singular tip edges. They are a low-risk visual/topology smoothing idea only, not a finished finite-tip repair.

Current accepted source remains:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb
```

Accepted native parameter values remain:

| Control | Current value |
|---|---:|
| `RADIUS` | `190.5` |
| `NOB` | `3` |
| `RADIUS_HUB_NORMALIZED` | `0.30` |
| `PITCH_DELTA` | `0.47855286751601` |
| `SKEW_TIP` | `0.30` |
| `RAKE_TIP` | `0.15` |
| `TIP_PARAMETER` | `0.05` |
| `TIP_SMOOTHING` | `0.15` |

## Probe

Run:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_source_probe_20260529_singular_tail_001
```

Remote run:

```text
C:\Users\ohara\codex_cse_runs\caeses_propellertip_source_probe\caeses44_propellertip_source_probe_20260529_singular_tail_001
```

Evidence:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_source_probe_20260529_singular_tail_001\topology_audit.csv
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_source_probe_20260529_singular_tail_001\source_probe_export_summary.json
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_source_probe_20260529_singular_tail_001\source_probe_summary.json
```

The singular-tail source edits keep the original collapsed terminal point, but add a finite near-tip control row before it. This tests whether CAESES can smooth the terminal tip region while preserving the downstream native BRep chain.

## Topology Results

| Case | Full prop? | Faces | Edges | `xMax` mm | min edge mm | edges `<0.1 mm` | min tip face mm2 | Decision |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `current_smooth_reference` | yes | `27` | `61` | `189.023695` | `0.0` | `3` | `66.9796` | current accepted |
| `singular_tail_e001` | yes | `27` | `61` | `189.023695` | `0.0` | `3` | `73.6737` | not enough |
| `singular_tail_e0025` | yes | `27` | `61` | `189.023695` | `0.0` | `3` | `73.6921` | not enough |
| `terminal_tipmid_s015` | no, hub-only final | `9` | `19` | `67.8019` | `1.9949` | `0` | n/a | reject |
| `terminal_is_e001` | no, hub-only final | `9` | `19` | `67.8019` | `1.9949` | `0` | n/a | reject |
| `terminal_is_e005` | no, hub-only final | `9` | `19` | `67.8019` | `1.9949` | `0` | n/a | reject |

`terminal_is_e0025` was blocked by the CAESES two-instance limit during this run, but the neighboring terminal-ring cases are already rejected because the final BRep exports hub-only geometry.

## Interpretation

The singular-tail edit shows the source feature can be modified without breaking the full-prop BRep, but it does not solve the topology problem that matters for robust CFD/DOE: the exported final propeller still contains the singular terminal-edge signature.

The open finite terminal-ring edits solve the single-blade edge signature but break downstream final BRep construction. That means the next viable native CAESES attempt is not another open terminal row. It must be a genuinely closed finite tip cap/surface that the existing `|02_solid|blade|blade` and `|02_solid|final` BRep chain accepts.

## Industry-Standard Gate

For marine propeller CFD, the geometry source should pass these gates before any DOE:

1. CAESES native parameter readback matches the intended 15 x 23 in, 3-blade, 4.5 in hub setup.
2. Exported BRep/STEP remains a full propeller, not hub-only or blade-sheet-only geometry.
3. Tip and trailing-edge topology has no tiny broken faces/edges that destabilize Fluent meshing.
4. Fluent can read, mesh, and solve the geometry with stable prop-wall force and moment reports.
5. Only after a converged, physically plausible open-water baseline should Workbench DOE/RSO rank variants.

The current singular-tail probe clears gates 1 and 2 only. It does not clear gate 3.

## Next Step

Keep `TIP_PARAMETER=0.05` and `TIP_SMOOTHING=0.15` as the CFD-capable branch while preparing the ACT/Workbench parameter bridge around the current native parameters. If tip cleanup is resumed, do it as a copy-only closed-cap Feature Definition/BRep proof, and ask the user to close CAESES before any in-place `.fdb` edit.
