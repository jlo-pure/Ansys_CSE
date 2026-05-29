# R4BGD11_000 Visual Inspection Checklist

Open this Codex-owned Workbench project on the CFD PC:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

Candidate:

```text
R4BGD11_000_D54_RV032_B28_PR314
7 main + 7 splitter
ShroudDiameterOption = Diameter
PR = 3.14
D5 = 66.1759 mm
MachU5 = 1.24733
MrelLEshr = 1.08631
B5 / BGD TE span = 9.5089 mm
```

Before CFX, inspect the BladeEditor / DesignModeler geometry directly. The BGD plots and preview are screening aids only, not CAD proof.

Pass only if all items are true:

```text
1. The wheel is visibly 7 main + 7 splitter, not 16 full blades.
2. The shroud/exducer exit is compact and physically smooth.
3. There is no shroud hook, cusp, reversed tail, or sudden nonphysical wall step.
4. Hub and shroud are continuous from inlet through exducer/outlet.
5. Splitters are staggered normally and do not collapse into main blades, casing, hub, or each other.
6. LE throat, TE, tip, and exducer regions look meshable.
7. No obvious surface self-intersection, negative passage, blocked throat, or twisted outlet face is visible.
```

Record the result from the local repo after inspection. Prefer the wrapper because it also refreshes readiness, rebuilds the HTML report, and resyncs the CFD-host package:

```powershell
.\tools\update-r4bgd11-visual-workflow.ps1 -Status pass -Inspector "<name>" -Notes "<short visual finding>" -ElementCount 324000
```

If it fails:

```powershell
.\tools\update-r4bgd11-visual-workflow.ps1 -Status fail -Inspector "<name>" -Notes "<short blocker>" -ElementCount 324000
```

Manual fallback if only the raw record should be changed:

```powershell
.\tools\set-r4bgd11-visual-confirmation.ps1 -Status pass -Inspector "<name>" -Notes "<short visual finding>"
.\tools\test-r4bgd11-pre-cfx-readiness.ps1 -ElementCount <trusted_element_count>
```

Do not launch CFX until `ReadyForCfxKeDiagnostic` is true.
