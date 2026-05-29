# Rev4 Workbench RSO Status

## Purpose

Rev4 switches the next compressor search from direct BladeGen curve edits to ANSYS Workbench Response Surface Optimization.

Use this project to pick the next meanline target before promoting a candidate back through BladeGen, Vista TF, TurboGrid, k-epsilon screening, and SST validation.

## Project To Open

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_rso\CODEX_TT_650_67MM_4_RSO.wbpj
```

Open the `Response Surface Optimization` system in Workbench. It contains:

- `CCDM`: Vista CCD compressor meanline system.
- `RSO`: Workbench `Response Surface Optimization` system.
- `Response Surface`: updated successfully.
- `Optimization`: updated successfully, but detailed objective setup still needs GUI/API confirmation.

## RSO API Findings

Workbench 2025 R2 exposes these journal template names:

```text
Response Surface Optimization
Response Surface
Direct Optimization
Goal-Driven Optimization
```

An isolated scratch probe verified:

- `GetTemplate(TemplateName="Response Surface Optimization").CreateSystem()` works.
- RSO components are named `Response Surface` and `Optimization`.
- Both RSO containers expose `GetModel()`.
- `Response Surface` model properties can be set by journal dictionary.
- Individual RSO parameter bound setting did not work through the obvious `SetEntityProperties` route, so do not assume scripted per-parameter bound edits are solved yet.

The standard project-open runner timed out while loading existing Rev3/DP145 projects. Creating a fresh no-project Rev4 RSO project worked in about 35 seconds and left no new Workbench processes.

## Design Points

Rev4 created 22 design points around the twin-turbo target:

```text
Pressure ratio class: 3.15 to 3.32
Mass flow class: 0.255 to 0.274 kg/s per turbo
Speed class: 120000 to 125000 rev/min
Hard diameter gate: D5 <= 67 mm
Hard tip-speed gate: MachU5 <= 1.25
LE shroud relative Mach target: near 1.10 or lower
Blade concepts: 11 full, 10 full, 6 main + 6 splitter, 7 main + 7 splitter
```

One deliberately aggressive point failed:

```text
R4_010_RELVEL_LOW: RelVelRatio = 0.27
Reason: Vista CCD maximum iterations exceeded finding hub point
```

That is useful boundary evidence; do not use it as an updated point.

## Screening Result

Local ranked CSV:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV4_RSO_screening_rank.csv
```

Best strict point:

```text
DP 3
PR input: 3.15
Mass flow: 0.2645 kg/s
Speed: 122500 rev/min
NMain/NSplit: 11 / 0
EtaPoly: 81.94%
MachU5: 1.2495
D5: 66.293 mm
MrelLEshr: 1.043
```

Best near-miss directions at the 3.24 pressure-ratio class:

```text
DP 5: lower flow, EtaPoly 82.41%, MachU5 1.2597, D5 66.832 mm
DP 18: 7 main + 7 splitter, EtaPoly 82.01%, MachU5 1.2593, D5 66.810 mm
DP 17: 6 main + 6 splitter, EtaPoly 82.12%, MachU5 1.2621, D5 66.958 mm
DP 13: lower backsweep, EtaPoly 82.16%, MachU5 1.2629, D5 67.000 mm
```

Interpretation:

- The 67 mm diameter gate is reachable.
- The 3.24 pressure-ratio class is still just over the meanline tip-Mach cap.
- Splitter concepts are plausible and reduce full-blade count, but they do not solve MachU5 by themselves.
- The next RSO refinement should focus around `P3` speed, `P2` mass flow, `P8` backsweep, and the `6+6` / `7+7` splitter choices.

## Next Action

Use Rev4 RSO for a second refinement pass:

1. Add points between `DP 3`, `DP 5`, `DP 13`, `DP 17`, and `DP 18`.
2. Keep `D5 <= 67 mm` and `MachU5 <= 1.25` as hard gates.
3. Search for the highest pressure ratio and flow that remains inside those gates.
4. Prefer realistic blade concepts over high full-blade counts.
5. Promote only one or two RSO-selected candidates into BladeGen/CFX.

Do not continue direct BladeGen curve edits until the Rev4 RSO pass selects the next meanline candidate.
