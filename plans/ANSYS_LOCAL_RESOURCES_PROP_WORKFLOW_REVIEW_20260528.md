# Ansys Local Resources Prop Workflow Review - 2026-05-28

## Scope

Reviewed `C:\AI_projects\Ansys_CSE\resources`, which contains 245 local PDF manuals totaling about 2.5 GB. These are primarily Ansys 2023 R1 manuals. They are useful for Ansys-side workflow decisions, but they do not include CAESES/Friendship Systems feature documentation.

## Most Relevant Local PDFs

| Topic | Local PDF | Useful pages found |
| --- | --- | --- |
| Fluent watertight meshing workflow | `C:\AI_projects\Ansys_CSE\resources\Ansys_Fluent_Users_Guide.pdf` | 297, 319, 320 |
| Propeller/hub collar and component mesh examples | `C:\AI_projects\Ansys_CSE\resources\Ansys_Fluent_Users_Guide.pdf` | 459 |
| Moving reference frames / MRF | `C:\AI_projects\Ansys_CSE\resources\Ansys_Fluent_Users_Guide.pdf` | 1717, 1731, 1741-1744 |
| Sliding mesh | `C:\AI_projects\Ansys_CSE\resources\Ansys_Fluent_Users_Guide.pdf` | 1749-1757, 1763-1764 |
| Meshing local sizing, inflation, named selections | `C:\AI_projects\Ansys_CSE\resources\ANSYS_Meshing_Users_Guide.pdf` | 78-79, 167, 171, 262, 265 |
| Geometry cleanup before analysis | `C:\AI_projects\Ansys_CSE\resources\SpaceClaim_Documentation.pdf` | 888-889, 929-930 |
| Workbench/Fluent handoff from Discovery or SpaceClaim | `C:\AI_projects\Ansys_CSE\resources\Discovery_Documentation.pdf`; `C:\AI_projects\Ansys_CSE\resources\SpaceClaim_Documentation.pdf` | Discovery 60, 709; SpaceClaim 996 |
| SpaceClaim driving dimensions / Workbench parameters | `C:\AI_projects\Ansys_CSE\resources\SpaceClaim_Documentation.pdf` | 1192, 1195 |
| Workbench parameter and design point loop | `C:\AI_projects\Ansys_CSE\resources\Workbench_Users_Guide.pdf` | 230, 279, 306-307 by table reference |
| DesignXplorer DOE/RSO and candidate verification | `C:\AI_projects\Ansys_CSE\resources\DesignXplorer_Users_Guide.pdf` | 21, 28, 82-83, 213-214 |
| optiSLang sensitivity/optimization workflow | `C:\AI_projects\Ansys_CSE\resources\optiSLang_Users_Guide.pdf` | 71, 74, 95 |
| ACT task properties and design point integration | `C:\AI_projects\Ansys_CSE\resources\ACT_Customization_Guide_for_Workbench.pdf` | 18-19, 122-123 |

## Workflow Impact

1. The local Fluent documentation supports the current industry-standard staging: steady MRF is a screening approximation for rotating machinery, while sliding mesh is the transient validation path when rotor/stator or blade-passage unsteadiness matters. For this propeller project, keep MRF for robust DOE screening only after geometry and mesh gates pass; reserve sliding mesh for final validation or if MRF response remains suspect.

2. The Fluent watertight workflow pages match the structure already used by the PyFluent/Fluent Meshing tools: import geometry, add local sizing, generate surface mesh, set periodic boundaries when used, describe geometry, create/update regions, add boundary layers, generate volume mesh, update boundaries, and improve mesh.

3. The Fluent propeller/hub collar/component mesh example is relevant if we pivot to overset or component/collar mesh strategies. It does not replace the current two-zone MRF path, but it is useful evidence for a later propeller-specific moving mesh or overset branch.

4. The Meshing guide confirms why clean named selections and labels matter. It calls out overlapping named selections as an export problem and supports our decision to audit wall labels before trusting force/torque reports.

5. SpaceClaim/Discovery docs support using CAD-native repair tools for small/sliver faces and short edges, but the industry-standard gate remains shape preservation. A repair that removes short edges by collapsing the blade or changing wetted loading is not acceptable for CFD ranking.

6. DesignXplorer docs support the rule that response-surface candidates must be verified by updating actual design points. That matches the current policy: no broad DOE/RSO until the CAESES geometry regeneration, mesh, and MRF response gates are stable.

7. optiSLang is available as a later workflow option, but the local docs do not change the immediate path. Workbench Parameter Set plus DesignXplorer remains sufficient for first controlled DOE/RSO once the geometry gate is fixed.

8. The ACT/Workbench docs are useful for maintaining the CAESES 4.4 bridge, but they do not answer CAESES-native `propellertip` internals. For the tip smoothing problem, the needed source is still CAESES GUI type documentation, installed CAESES feature definitions, or direct `.fdb`/`.fdf` probing.

## Current Decision

Use `resources` as the offline Ansys reference library for Fluent/Meshing/SpaceClaim/Workbench/DesignXplorer decisions. It is not a substitute for CAESES-specific documentation. The next prop-specific technical action remains finding a source-preserving CAESES finite-tip control or replacing the singular `propellertip` cap with a rounded/elliptical finite-tip feature, then rerunning topology, mesh, and short real-op MRF gates.
