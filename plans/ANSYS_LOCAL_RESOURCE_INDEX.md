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

### Workbench Output Parameters (Response Fields) from CFD-Post

Manual: `Ansys_CFD-Post_Users_Guide.pdf`, section 3.6.1 "Expressions Tree View" and 3.6.2.1.

Useful search:

```powershell
rg -ni "Use as Workbench Output Parameter|parameterized expressions are saved|Design Exploration" scratch\resources_text\Ansys_CFD-Post_Users_Guide.pdf.txt
```

Key text:

- "Specifies the expressions that are to be used as parameters in a Design Exploration session. **These parameterized expressions are saved to the CFD-Post state file.** ... right-click the expression and select Use as Workbench Input Parameter or Use as Workbench Output Parameter. The icon next to the expression changes to help identify it as a parameterized expression."
- For a result/derived expression (one that does not influence CFX-Pre), use **Use as Workbench output parameter** in CFD-Post. Input parameters that influence the solve must instead be set via the CFX-Pre Expression shortcut menu.

Workflow impact (`CW_8.cse` / `TW_7.cse` response-field auto-expose, branch `cse-wb-output-params`):

- The CCL representation of "Use as Workbench output parameter" is a top-level `PARAMETERIZATION:` block, one `RESPONSE FIELD:<expr>` per exposed expression (`Expression Name = <expr>`, `Method = Expression`). Confirmed in the saved `.cst` from `IE_CW_VTF_files\dp196`.
- Because the docs confirm these are stored in the state/session file, emitting the `PARAMETERIZATION` block from the report `.cse` is the documented, supported way to auto-expose the objective + constraint aliases (A00-A20 / B00-B26) - no manual right-click per expression. These are output (result) expressions, which correctly belong in CFD-Post, not CFX-Pre.
- Live registration into the Workbench Parameter Set still requires CFD-Post to run inside the Workbench project (Design Exploration context), not standalone batch - which is why the final check is a GUI/Workbench load, not the headless `-BaselineRun`.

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

## Full Manual Inventory

Complete list of the 245 PDFs (Ansys 2023 R1). Identical filenames at both locations: `C:\AI_projects\Ansys_CSE\resources` (Right PC) and `C:\ai_left_pc\ansys_help_pdfs` (left / CFD PC). Sizes in MB.

| Manual (.pdf) | MB |
| --- | --- |
| 3D_Sounds_Player_Users_Guide.pdf | 1 |
| ACP_Tutorials.pdf | 0.7 |
| ACP_Users_Guide.pdf | 28.3 |
| ACT_Customization_Guide_for_DesignModeler.pdf | 0.6 |
| ACT_Customization_Guide_for_DesignXplorer.pdf | 0.7 |
| ACT_Customization_Guide_for_Electronics_Desktop.pdf | 0.6 |
| ACT_Customization_Guide_for_Fluent.pdf | 0.6 |
| ACT_Customization_Guide_for_Mechanical.pdf | 1.8 |
| ACT_Customization_Guide_for_SpaceClaim.pdf | 0.3 |
| ACT_Customization_Guide_for_Workbench.pdf | 3.7 |
| Additive_Manufacturing_Beta_Features.pdf | 3.1 |
| Additive_Manufacturing_Tutorials.pdf | 15 |
| Additive_Prep_Users_Guide.pdf | 12.2 |
| Additive_Print_and_Science_Calibration_Guide.pdf | 1.9 |
| Additive_Print_and_Science_Users_Guide.pdf | 12.2 |
| Ansys_ACT_API_Reference_Guide.pdf | 61.5 |
| Ansys_ACT_Developers_Guide.pdf | 4.8 |
| Ansys_ACT_XML_Reference_Guide.pdf | 9.6 |
| ANSYS_Autodyn_Users_Manual.pdf | 32.2 |
| Ansys_CFD-Post_Tutorials_2023_R1.pdf | 1.8 |
| Ansys_CFD-Post_Users_Guide.pdf | 8.3 |
| Ansys_CFX_Introduction.pdf | 1.3 |
| Ansys_CFX_Reference_Guide.pdf | 11.2 |
| Ansys_CFX_Tutorials_2023_R1.pdf | 12.8 |
| Ansys_CFX-Pre_Users_Guide.pdf | 6.3 |
| Ansys_CFX-Solver_Manager_Users_Guide.pdf | 2.4 |
| Ansys_CFX-Solver_Modeling_Guide.pdf | 13.4 |
| Ansys_CFX-Solver_Theory_Guide.pdf | 19.3 |
| Ansys_Chemkin-Pro_Advanced_Analysis_Guide.pdf | 2.3 |
| Ansys_Chemkin-Pro_Application_Programming_Interface_Manual.pdf | 1.6 |
| Ansys_Chemkin-Pro_Getting_Started_Guide.pdf | 4.4 |
| Ansys_Chemkin-Pro_Input_Manual.pdf | 5.4 |
| Ansys_Chemkin-Pro_LPCVD_Thermal_Analyzer_and_Furnace_Manual.pdf | 2.1 |
| Ansys_Chemkin-Pro_Reaction_Workbench_Users_Manual.pdf | 3.8 |
| Ansys_Chemkin-Pro_Theory_Manual.pdf | 15.5 |
| Ansys_Chemkin-Pro_Tutorials_2023_R1.pdf | 23.6 |
| Ansys_Chemkin-Pro_Visualization_Manual.pdf | 2 |
| Ansys_Distributed_Compute_Gateway_Users_Guide.pdf | 2.7 |
| Ansys_Energico_Tutorials_2023_R1.pdf | 4.9 |
| Ansys_Energico_Users_Guide.pdf | 5.6 |
| Ansys_EnSight_Beta_Manual.pdf | 1.2 |
| Ansys_Explicit_Dynamics_Analysis_Guide.pdf | 7.9 |
| Ansys_FENSAP-ICE_in_Ansys_Workbench_Users_Guide.pdf | 3.7 |
| Ansys_FENSAP-ICE_Tutorial_Guide_2023_R1.pdf | 47.5 |
| Ansys_FENSAP-ICE_User_Manual.pdf | 30.7 |
| Ansys_Fluent_as_a_Server_Users_Guide.pdf | 2.5 |
| Ansys_Fluent_in_Ansys_Workbench_Users_Guide.pdf | 3.1 |
| Ansys_Fluent_Migration_Manual.pdf | 0.8 |
| Ansys_Fluent_Text_Command_List.pdf | 4.1 |
| Ansys_Fluent_Theory_Guide.pdf | 53.2 |
| Ansys_Fluent_Tutorial_Guide_2023_R1.pdf | 89.4 |
| Ansys_Fluent_UDF_Manual.pdf | 14.4 |
| Ansys_Fluent_Users_Guide.pdf | 178.2 |
| Ansys_Fluent_Workbench_Tutorial_Guide_2023_R1.pdf | 4.6 |
| Ansys_Fluid_Dynamics_Verification_Manual.pdf | 7.5 |
| Ansys_Forte_Best_Practices.pdf | 1.5 |
| Ansys_Forte_Quick_Start_Guide_2023_R1.pdf | 1.2 |
| Ansys_Forte_Theory_Manual.pdf | 4.5 |
| Ansys_Forte_Tutorials_2023_R1.pdf | 10.9 |
| Ansys_Forte_Users_Guide.pdf | 9.4 |
| Ansys_ICEM_CFD_Help_Manual.pdf | 13.9 |
| Ansys_ICEM_CFD_Programmers_Guide.pdf | 1.4 |
| Ansys_ICEM_CFD_Tutorial_Manual_2023_R1.pdf | 8.7 |
| Ansys_ICEM_CFD_Users_Manual.pdf | 1.7 |
| Ansys_Icepak_Tutorials_2023_R1.pdf | 43.9 |
| Ansys_Icepak_Users_Guide.pdf | 25 |
| ANSYS_Inc._Installation_Guides.pdf | 3.5 |
| Ansys_Inc._Licensing_Guide.pdf | 0.5 |
| ANSYS_Inc_Installation_and_Licensing_Tutorials_2023_R1.pdf | 1.2 |
| Ansys_Known_Issues_and_Limitations.pdf | 0.4 |
| ansys_license_management_guide.pdf | 1.9 |
| Ansys_Licensing_Portal_Administrators_Guide.pdf | 0.3 |
| Ansys_Licensing_Portal_Users_Guide.pdf | 0.3 |
| Ansys_LPBF_Simulation_Guide.pdf | 6.1 |
| Ansys_LS-PrePost_Users_Guide.pdf | 0.2 |
| ANSYS_Mechanical_APDL_Acoustic_Analysis_Guide.pdf | 2.7 |
| ANSYS_Mechanical_APDL_Advanced_Analysis_Guide.pdf | 4.7 |
| Ansys_Mechanical_APDL_as_a_Server_Users_Guide.pdf | 0.3 |
| ANSYS_Mechanical_APDL_Basic_Analysis_Guide.pdf | 4.9 |
| Ansys_Mechanical_APDL_Command_Reference.pdf | 22.4 |
| ANSYS_Mechanical_APDL_Connection_Users_Guide.pdf | 0.7 |
| ANSYS_Mechanical_APDL_Contact_Technology_Guide.pdf | 7.5 |
| ANSYS_Mechanical_APDL_Coupled-Field_Analysis_Guide.pdf | 6.6 |
| Ansys_Mechanical_APDL_Cyclic_Symmetry_Analysis_Guide.pdf | 3.5 |
| ANSYS_Mechanical_APDL_Element_Reference.pdf | 19 |
| ANSYS_Mechanical_APDL_Feature_Archive.pdf | 7.8 |
| ANSYS_Mechanical_APDL_Fluids_Analysis_Guide.pdf | 0.9 |
| Ansys_Mechanical_APDL_Fracture_Analysis_Guide.pdf | 7.6 |
| ANSYS_Mechanical_APDL_Introductory_Tutorials.pdf | 1.7 |
| ANSYS_Mechanical_APDL_Low-Frequency_Electromagnetic_Analysis_Guide.pdf | 5.7 |
| ANSYS_Mechanical_APDL_Material_Reference.pdf | 13.8 |
| ANSYS_Mechanical_APDL_Modeling_and_Meshing_Guide.pdf | 4.5 |
| ANSYS_Mechanical_APDL_Multibody_Analysis_Guide.pdf | 1.7 |
| ANSYS_Mechanical_APDL_Nonlinear_Adaptivity_Analysis_Guide.pdf | 7.5 |
| ANSYS_Mechanical_APDL_Operations_Guide.pdf | 1.2 |
| ANSYS_Mechanical_APDL_Parallel_Processing_Guide.pdf | 0.8 |
| ANSYS_Mechanical_APDL_Performance_Guide.pdf | 0.8 |
| ANSYS_Mechanical_APDL_Programmers_Reference.pdf | 3.1 |
| ANSYS_Mechanical_APDL_Rotordynamic_Analysis_Guide.pdf | 3.8 |
| ANSYS_Mechanical_APDL_Structural_Analysis_Guide.pdf | 10.4 |
| Ansys_Mechanical_APDL_Substructuring_Analysis_Guide.pdf | 1.5 |
| ANSYS_Mechanical_APDL_Technology_Showcase_Example_Problems.pdf | 64.5 |
| ANSYS_Mechanical_APDL_Theory_Reference.pdf | 42 |
| ANSYS_Mechanical_APDL_Thermal_Analysis_Guide.pdf | 2.2 |
| Ansys_Mechanical_APDL_Verification_Manual.pdf | 31.5 |
| ANSYS_Mechanical_Tutorials_2023_R1.pdf | 13.7 |
| Ansys_Mechanical_Users_Guide.pdf | 65.6 |
| Ansys_Mechanism_Reduction_Best_Practices.pdf | 0.4 |
| ANSYS_Meshing_Tutorial_Guide_2023_R1.pdf | 2.9 |
| ANSYS_Meshing_Users_Guide.pdf | 25.6 |
| Ansys_Minerva_Beta_Features.pdf | 0.3 |
| Ansys_Minerva_Configuration_Guide.pdf | 6.5 |
| Ansys_Minerva_Installation_Guide.pdf | 0.5 |
| Ansys_Minerva_Legal_Notices.pdf | 0.6 |
| Ansys_Minerva_Troubleshooting_Guide.pdf | 1.2 |
| Ansys_Minerva_Users_Guide.pdf | 12.3 |
| Ansys_Model_Fuel_Library_Getting_Started_Guide.pdf | 1.1 |
| Ansys_Parametric_Design_Language_Guide.pdf | 1.6 |
| Ansys_Polyflow_Examples_Manual.pdf | 0.2 |
| Ansys_Polyflow_in_Ansys_Workbench_Users_Guide.pdf | 1.8 |
| Ansys_Polyflow_Tutorial_Guide_2023_R1.pdf | 11.5 |
| Ansys_Polyflow_Users_Guide.pdf | 20.2 |
| Ansys_Polymat_Users_Guide.pdf | 5.2 |
| Ansys_Polystat_Users_Guide.pdf | 4.6 |
| Ansys_Reaction_Workbench_Tutorial_Guide_2023_R1.pdf | 1.2 |
| Ansys_Release_Notes.pdf | 8.2 |
| Ansys_Remote_Solve_Manager_Users_Guide.pdf | 3.1 |
| Ansys_Resolved_Issues_and_Limitations.pdf | 0.4 |
| Ansys_Scripting_in_Mechanical_Guide.pdf | 6.6 |
| Ansys_Sound_Analysis_and_Specification_Users_Guide.pdf | 13.7 |
| Ansys_Sound_ASD_Designer_Users_Guide.pdf | 4.3 |
| Ansys_Sound_ASD_FRF_Users_Guide.pdf | 0.6 |
| Ansys_Sound_ASD_GeneBOX_Users_Guide.pdf | 2.2 |
| Ansys_Sound_ASDforEV_Users_Guide.pdf | 3.7 |
| Ansys_Sound_Car_Sound_Simulator_Users_Guide.pdf | 2.8 |
| Ansys_Sound_Jury_Listening_Test_Users_Guide.pdf | 2.2 |
| Ansys_Sound_VR_Sound_Users_Guide.pdf | 1.9 |
| Ansys_Tire_Analysis_Guide.pdf | 3.4 |
| Ansys_TurboGrid_Introduction.pdf | 0.5 |
| Ansys_TurboGrid_Reference_Guide.pdf | 0.7 |
| Ansys_TurboGrid_Tutorials_2023_R1.pdf | 1.8 |
| Ansys_TurboGrid_Users_Guide.pdf | 3.7 |
| Ansys_TurboSystem_Users_Guide.pdf | 12.4 |
| Ansys_Viewer_Users_Guide.pdf | 1.5 |
| Ansys_Workbench_Verification_Manual.pdf | 17.9 |
| aqlref.pdf | 0.4 |
| Aqwa_AQL_Manual.pdf | 0.3 |
| Aqwa_Graphical_Supervisor_Users_Guide.pdf | 9 |
| Aqwa_Reference_Manual.pdf | 2.9 |
| Aqwa_Theory_Manual.pdf | 11.1 |
| Aqwa_Users_Manual.pdf | 16.3 |
| aqwa-flow.pdf | 0 |
| AqwaFlow_Manual.pdf | 0.2 |
| AqwaReader_Manual.pdf | 0.4 |
| aqwa-wave.pdf | 1 |
| AqwaWave_Manual.pdf | 0.6 |
| Autodyn_Composite_Modeling_Guide.pdf | 2.5 |
| Autodyn_Parallel_Processing_Guide.pdf | 5 |
| Autodyn_Users_Subroutines_Guide.pdf | 1.5 |
| AVxcelerate_Asset_Preparation_2023_R1_Users_Guide.pdf | 15.2 |
| AVxcelerate_Lighting_and_Sensors_2023_R1_Installation_Guide.pdf | 0.6 |
| AVxcelerate_Lighting_and_Sensors_2023_R1_Users_Guide.pdf | 17 |
| AVxcelerate_Sensors_2023_R1_Installation_Guide.pdf | 0.6 |
| AVxcelerate_Sensors_Simulator_2023_R1_Users_Guide.pdf | 4.2 |
| CAD_Integration.pdf | 1.5 |
| Chemkin-Pro_Beta_Features_Manual.pdf | 0.4 |
| Composites_Beta_Features.pdf | 1 |
| Cure_Simulation.pdf | 0.2 |
| DCS_for_Design_Points_Guide.pdf | 2.5 |
| DCS_Tutorials.pdf | 0.6 |
| DED_Simulation_Guide.pdf | 2.1 |
| DesignModeler_Users_Guide.pdf | 14.4 |
| DesignXplorer_Optimization_Tutorials_2023_R1.pdf | 12.6 |
| DesignXplorer_Users_Guide.pdf | 13.4 |
| Discovery_Beta_Features_Documentation.pdf | 3.6 |
| Discovery_Documentation.pdf | 34 |
| Discovery_Extensibility_and_Add-ins_Developer_Guide.pdf | 1.2 |
| Discovery_Installation_Guide.pdf | 0.6 |
| Distortion_Compensation_Guide.pdf | 1.1 |
| DM_modelling.pdf | 1 |
| Engineering_Data_Users_Guide.pdf | 2.1 |
| EnSight_Installation_and_Licensing_Guide.pdf | 0.4 |
| FENSAP-ICE_Beta_Features_Manual.pdf | 4.9 |
| Fluent_Beta_Features_Manual.pdf | 30.2 |
| Fluent_EnSight_Considerations.pdf | 1.6 |
| Forming_Users_Guide.pdf | 7.7 |
| Forte_Additional_Resources_Guide.pdf | 0.2 |
| Forte_Beta_Features_Manual.pdf | 0.4 |
| GettingStarted.pdf | 3.3 |
| HowTo.pdf | 29.8 |
| InterfaceManual.pdf | 3.4 |
| Legal_Notices.pdf | 4.6 |
| Licensing-as-a-Service_API_Error_Responses.pdf | 0.2 |
| LS-DYNA_Beta_Features.pdf | 0.4 |
| LS-DYNA_Keyword_and_Theory_Manuals.pdf | 0.2 |
| LS-DYNA_Users_Guide.pdf | 5.3 |
| LS-Run_Users_Guide.pdf | 0.4 |
| Material_Designer_Beta_Features.pdf | 0.6 |
| Material_Designer_Users_Guide.pdf | 5.1 |
| Mechanical_Add-ons_Guide.pdf | 9.9 |
| Mechanical_Beta_Features.pdf | 1.8 |
| Mechanical_Object_Reference.pdf | 10.8 |
| Methods_for_Multi-Disciplinary_Optimization_and_Robustness_Analysis.pdf | 5.9 |
| Motion_Beta_Features.pdf | 5 |
| Motion_Drivetrain_Tutorial.pdf | 1.7 |
| Motion_in_Workbench_User_Guide.pdf | 6.9 |
| Motion_Piston_Tutorial.pdf | 1.2 |
| Motion_Postprocessor_User_Guide.pdf | 14.5 |
| Motion_Preprocessor_User_Guide.pdf | 100.3 |
| Multistage_Cyclic_Symmetry_Analysis_Guide.pdf | 7.8 |
| optiSLang_and_Statistics_on_Structures_Beta_Features.pdf | 2.3 |
| optiSLang_Excel_Add-in_Guide.pdf | 0.9 |
| optiSLang_Installation_and_Licensing_Guide.pdf | 0.6 |
| optiSLang_Interfaces_and_Customization_Guide.pdf | 2.6 |
| optiSLang_Tutorials.pdf | 38.9 |
| optiSLang_Users_Guide.pdf | 28.7 |
| optiSLang_Web_Service_Installation_and_Configuration_Guide.pdf | 1 |
| optiSLang_Web_Service_Users_Guide.pdf | 1.8 |
| quickref.pdf | 0.2 |
| Remote_Solve_Manager_Tutorials_2023_R1.pdf | 2.2 |
| Running_Fluent_Using_a_Load_Manager.pdf | 1.2 |
| Sherlock_Beta_Features.pdf | 0.4 |
| Sherlock_Theory_Reference.pdf | 17.2 |
| Sherlock_Users_Guide.pdf | 47 |
| Short_Fiber_Composites_Guide.pdf | 1.5 |
| Short_Fiber_Composites_Tutorials.pdf | 10 |
| Sintering_Calibration_Guide.pdf | 1.2 |
| Sintering_Simulation_Guide.pdf | 0.5 |
| SpaceClaim_Documentation.pdf | 50.2 |
| Speos_2023_R1_Users_Guide.pdf | 29.8 |
| Speos_for_NX_2023_R1_Users_Guide.pdf | 24.4 |
| Speos_HPC_2023_R1_Users_Guide.pdf | 0.8 |
| Speos_Labs_2023_R1_Users_Guide.pdf | 14.3 |
| Statistics_on_Structures_Tutorials.pdf | 17.4 |
| Statistics_on_Structures_Users_Guide.pdf | 6.3 |
| SyscBetaFeaturesGuide.pdf | 0.8 |
| System_Coupling_Settings_and_Commands_Reference.pdf | 1.2 |
| System_Coupling_Tutorials.pdf | 9.2 |
| System_Coupling_Users_Guide.pdf | 5.3 |
| UserManual.pdf | 27.1 |
| Using_Remote_Display_Technologies_with_Ansys_Workbench_Products.pdf | 0.3 |
| Workbench_Beta_Features_Manual.pdf | 0.5 |
| Workbench_Scripting_Guide.pdf | 15.7 |
| Workbench_Technology_Showcase_Example_Problems.pdf | 85.7 |
| Workbench_Users_Guide.pdf | 12 |
