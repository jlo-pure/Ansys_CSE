# Ansys Local Resource Index

## Purpose

Use this index before guessing about CFX-Post CEL syntax, Vista TF variable meaning, turbomachinery angle conventions, TurboGrid mesh controls, Workbench parameters, or DesignXplorer/RSO workflow. The local reference library lives in:

```text
C:\AI_projects\Ansys_CSE\resources
```

The folder currently contains 245 Ansys PDF manuals. The most-used manuals have searchable text extracted under:

```text
C:\AI_projects\Ansys_CSE\scratch\resources_text
```

If a needed PDF is not yet extracted, use the bundled workspace Python and `pypdf` to extract only that manual into `scratch\resources_text`.

## Left / CFD PC mirror (air-gapped host)

The same full Ansys 2023 R1 manual set (245 PDFs, ~2.4 GB) is mirrored on the left / CFD PC (`cfd`) at:

```text
C:\ai_left_pc\ansys_help_pdfs
```

Read these directly when working **on the air-gapped CFD host**, where the Right-PC `resources\` path is not reachable. Filenames are identical to the High-Value table below, so every `resources\<name>.pdf` maps to `C:\ai_left_pc\ansys_help_pdfs\<name>.pdf` on that box. Open over SSH, e.g.:

```powershell
ssh cfd "powershell -NoProfile -Command \"Start-Process 'C:\ai_left_pc\ansys_help_pdfs\Ansys_CFD-Post_Users_Guide.pdf'\""
```

Most relevant to this project (all present at that location):

| Topic | Manual (under `C:\ai_left_pc\ansys_help_pdfs\`) |
| --- | --- |
| CFX-Post CEL / CCL / session behavior, expression `PARAMETERIZATION` (Workbench response fields) | `Ansys_CFD-Post_Users_Guide.pdf` |
| CEL reducers (`areaAve`, `massFlowAve`, `maxVal`, ...) | `Ansys_CFX_Reference_Guide.pdf` |
| Vista TF variables, de Haller, incidence, angle sign conventions | `Ansys_TurboSystem_Users_Guide.pdf` |
| TurboGrid mesh sizing, boundary layer, y+ | `Ansys_TurboGrid_Users_Guide.pdf`, `Ansys_TurboGrid_Reference_Guide.pdf` |
| CFX solver modeling / turbulence / wall treatment | `Ansys_CFX-Solver_Modeling_Guide.pdf`, `Ansys_CFX-Solver_Theory_Guide.pdf` |
| Workbench output parameters, journals, design-point updates | `Workbench_Scripting_Guide.pdf`, `Workbench_Users_Guide.pdf` |
| DOE / RSO optimization | `DesignXplorer_Users_Guide.pdf`, `DesignXplorer_Optimization_Tutorials_2023_R1.pdf` |
| optiSLang optimization / robustness | `optiSLang_Users_Guide.pdf`, `optiSLang_Tutorials.pdf` |

## High-Value Manuals

| Question | Start Here | Why It Matters |
| --- | --- | --- |
| CFX-Post CEL expressions, CCL in CFD-Post, variables created by CFD-Post | `resources\Ansys_CFD-Post_Users_Guide.pdf` | Primary source for CFX-Post variables, command actions, CCL/session behavior, turbo-space behavior, and flow-angle sign conventions. |
| CEL reducers such as `ave`, `areaAve`, `lengthAve`, `massFlowAve`, `massFlowAveAbs`, `maxVal`, `minVal` | `resources\Ansys_CFX_Reference_Guide.pdf` | Primary source for expression-function syntax and averaging semantics. |
| Vista TF variable names, de Haller, incidence, deviation, choke ratio, compressor/turbine sign conventions | `resources\Ansys_TurboSystem_Users_Guide.pdf` | Primary source for Vista TF row variables and angle definitions. |
| TurboGrid mesh sizing, boundary layer refinement, first element offset, y+ method, expansion rate | `resources\Ansys_TurboGrid_Users_Guide.pdf`; `resources\Ansys_TurboGrid_Reference_Guide.pdf` | Primary source for TurboGrid mesh-control behavior before CFX runs. |
| CFX solver modeling, turbulence model meaning, wall treatment implications | `resources\Ansys_CFX-Solver_Modeling_Guide.pdf`; `resources\Ansys_CFX-Solver_Theory_Guide.pdf` | Use before changing k-epsilon/SST policy or interpreting y+ gates. |
| Workbench scripting, journal automation, design point updates | `resources\Workbench_Scripting_Guide.pdf`; `resources\Workbench_Users_Guide.pdf` | Use before changing Workbench batch journals or parameter update logic. |
| DesignXplorer DOE/RSO setup and candidate verification | `resources\DesignXplorer_Users_Guide.pdf`; `resources\DesignXplorer_Optimization_Tutorials_2023_R1.pdf` | Use before broad DOE/RSO changes; candidates still need direct verification runs. |
| Fluent/PyFluent propeller branch meshing and MRF/sliding mesh decisions | `resources\Ansys_Fluent_Users_Guide.pdf`; `plans\ANSYS_LOCAL_RESOURCES_PROP_WORKFLOW_REVIEW_20260528.md` | Use for propeller-specific Fluent/Meshing gates; not a CAESES-native source. |

## Known Useful Evidence

### CFX-Post Velocity Flow Angle

Manual: `scratch\resources_text\Ansys_CFD-Post_Users_Guide.pdf.txt`

Useful search:

```powershell
rg -n "Velocity Flow Angle|Velocity in Stn Frame Flow Angle|Flow Angle Sign|range of Velocity Flow Angle" scratch\resources_text\Ansys_CFD-Post_Users_Guide.pdf.txt
```

Relevant text-cache hits:

```text
1149: Velocity Flow Angle Sign in Each Quadrant on the Blade-to-Blade Plane
14529: The range of Velocity Flow Angle is from -180 deg to +180 deg
14658: Variables Created by CFD-Post
```

Workflow impact:

- Do not assume `Velocity Flow Angle` can be converted to incidence with a simple `90 [degree] - Velocity Flow Angle`.
- For the current TW incidence diagnostics, the old expression produced unrealistic values because it ignored the CFD-Post angle quadrant/sign convention.
- Keep diagnostic outputs for both raw and corrected beta while validating a new incidence convention.

### CEL Reducers and Averages

Manual: `scratch\resources_text\Ansys_CFX_Reference_Guide.pdf.txt`

Useful search:

```powershell
rg -n "areaAve|ave\\(|lengthAve|massFlowAve|massFlowAveAbs|maxVal|minVal" scratch\resources_text\Ansys_CFX_Reference_Guide.pdf.txt
```

Relevant text-cache hits:

```text
10725: areaAve(<Variable|Expression>)
10804: ave(<Variable|Expression>)
10867: lengthAve(<Variable|Expression>)
10921: massFlowAve(<Variable|Expression>)
10931: massFlowAveAbs(<Variable|Expression>)
10966: maxVal(<Variable|Expression>)
11211: For a mesh-independent result, use lengthAve, areaAve, volumeAve, or massFlowAve
11394: lengthAve is the 1D equivalent of areaAve
11539: massFlowAveAbs is viable when backflow/recirculation affects massFlowAve
```

Workflow impact:

- Use `lengthAve(...)@<line or row curve>` for true 1D locations when it evaluates correctly.
- Use `areaAve(...)@<surface>` for surfaces.
- Use `massFlowAve(...)@<2D flow surface>` for through-flow planes when direction is clean.
- Use `massFlowAveAbs(...)@<2D flow surface>` as a diagnostic when backflow or recirculation corrupts signed mass-flow averaging.
- Avoid plain `ave(...)` for optimizer-critical metrics unless the location/function combination makes the better reducer unavailable.
- If `maxVal(abs(<expression>))` fails in CFX-Post, define the absolute-value expression first, then reduce that named expression.

### Vista TF Variables and Sign Conventions

Manual: `scratch\resources_text\Ansys_TurboSystem_Users_Guide.pdf.txt`

Useful search:

```powershell
rg -n "Sign Convention|choke_ratio|de_haller|incidence|deviation|beta_flow|alpha_flow|slip factor" scratch\resources_text\Ansys_TurboSystem_Users_Guide.pdf.txt
```

Relevant text-cache hits:

```text
3107: Suggested preliminary checks include flow coefficient, de Haller, deviation, and diffusion factor
28549: Variables include r, z, cm, cu, p, t, pt, tt, s, error, choke_ratio
28565: choke_ratio is local mass flux divided by possible choke mass flux
28568: alpha_flow is absolute flow angle
28569: beta_flow is relative flow angle
28578: Variables include de_haller, cp_ideal, incidence, deviation, lambda
28607: incidence is at the leading edge
28608: deviation is at the trailing edge
29057: Appendix A: Sign Convention for Angles and Velocities in Vista TF
29120: Blade and flow angle sign examples for clockwise compressor/turbine cases
```

Workflow impact:

- For Vista TF compressor-wheel CEL, use the native row-loading variables when available:
  - `de_haller on VTF Row 1 Loading`
  - `incidence on VTF Row 1 Loading`
  - `deviation on VTF Row 1 Loading`
  - `choke_margin` or `choke` where exposed by the current Vista TF export
- Treat sign convention as machine-direction dependent. Do not mix CW/TW or compressor/turbine angle logic without checking the relevant Vista TF sign-convention section.
- Keep optimizer outputs compact: top aliases for objectives and constraints, detailed row diagnostics lower in the list.

### TurboGrid Boundary Layer and y+

Manual: `scratch\resources_text\Ansys_TurboGrid_Users_Guide.pdf.txt`

Useful search:

```powershell
rg -n "Boundary Layer Refinement Control|First Element Offset|Target Maximum Expansion Rate|y\\+|Expansion Rate" scratch\resources_text\Ansys_TurboGrid_Users_Guide.pdf.txt
```

Relevant text-cache hits:

```text
5630: Boundary Layer Refinement Control
5687: Constant First Element Offset
5721: Target Maximum Expansion Rate
5757: y+
5936: Boundary Layer
5941: Expansion Rate
```

Workflow impact:

- For early high-Re k-epsilon turbomachinery screening, target wall-function meshes, not wall-resolved SST meshes.
- Current repo policy remains:
  - k-epsilon screening: preferred average y+ about `50-100`, acceptable `30-150`, min generally above about `30`.
  - SST promoted/final validation: area-average y+ near `1`, most wall area around `1-2`, and max spikes diagnosed by wall region.
- Do not compare k-epsilon results from an SST mesh or call high-y+ SST final validation.

## Current Best Practices for CEL/CSE Work

- Expression names must start with a letter in the current CFX-Post/Workbench output context. Use `A00`, `B00`, `VTF 00`, or `TW 00`; do not start with `_` or a number.
- Avoid underscores in user-facing expression names unless already proven in the target tool. Spaces plus alphanumeric tokens are safer.
- Use priority prefixes so Workbench output selection sorts objectives and constraints at the top.
- For compact optimizer handoff:
  - `OBJ` first.
  - `CON` hard constraints next.
  - `INFO` diagnostics after.
  - Put detailed debug expressions lower or in a separate diagnostic script.
- For row/curve metrics in Vista TF, prefer native live row objects and chart-export scalarization in macros when direct CEL reductions are unreliable.
- Do not feed stale row CSV values into DOE/RSO. If a row file is older than `designPoint.wbdp`, force a fail sentinel or explicit freshness diagnostic.

## Gaps

- The Ansys manuals do not document CAESES-native `propellertip` internals. Use CAESES GUI type docs, feature definitions, `.fdb`/`.fdf` probing, or direct CAESES command tests for that branch.
- The Ansys 2023 R1 PDFs may lag installed Ansys 2025 R2 behavior. When a command is version-sensitive, verify with a small live smoke test on the CFD host before making it a durable automation rule.
