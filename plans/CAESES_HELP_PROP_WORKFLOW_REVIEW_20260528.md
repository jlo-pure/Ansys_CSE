# CAESES Help Propeller Workflow Review

Date: 2026-05-28

## Source

Local CAESES Help folder:

`C:\AI_projects\Ansys_CSE\resources\CAESES Help`

Files reviewed:

- `Geometry_Modeling\Blade_Modeling.html`
- `Graphical_User_Interface\Documentation.html`
- `Geometry_Modeling\Introduction.html`
- `Automation\Software_Connector\Introduction.html`
- `Automation\Software_Connector\Input_Geometry.html`
- `Batch_Mode\Introduction.html`
- `Integrations\ANSYS_ACT_App.html`

## Findings

### Marine Propeller Modeling

The local help confirms that CAESES has a specific marine-propeller modeling path through the generic blade object. The generic blade takes a 2D section feature definition and transforms it into 3D, with direct rake, skew, and pitch distributions. It is also the input to the propeller entity and PFF export path.

Workflow implication: keep CAESES as the geometry master for rake/skew/pitch/chord/camber/thickness distribution work. This supports the existing decision to avoid trying to make imported Ansys CAD dimensions become the master propeller parameters.

### Type Commands

The help confirms CAESES is object-oriented and command-driven. Type documentation is available inside the CAESES documentation browser by clicking the type icon on an object; set/get commands used by the GUI can be called from feature definitions or scripts.

Workflow implication: for missing low-level commands such as generic-blade radial/tip controls, the best source is the in-CAESES type documentation or direct command probes against the object. The static HTML help does not include `propellertip`, `FGenericBlade`, `setdensehubtip`, `setradiusatbegin`, or a detailed "Max Radius Normalized" property page.

### Batch Mode

The help explicitly describes CAESES batch mode as a geometry-engine workflow for external optimizers. The recommended pattern is to build the `.fdb` in the GUI, define design variables, configure export data on a scope, generate an `.fsc`, and run CAESES in the background for design candidates.

Workflow implication: our headless CAESES wrapper and Workbench ACT bridge match the intended architecture. In-place user-facing `.fdb` edits should still be done only after the user closes CAESES, with a backup.

### Software Connector

The Software Connector docs describe CAESES driving external meshing/analysis tools that run in batch mode, with exported geometry/input files, result values, and result files collected per design.

Workflow implication: CAESES can run Ansys externally, but for this project the cleaner route remains Workbench/PyFluent orchestration because we already have validated mesh/MRF gates, core-count rules, and artifact collection. CAESES-native connector setup is a possible later consolidation, not the next geometry blocker fix.

### ANSYS ACT App

The ACT app docs match the CAESES 4.4 integration we patched: add `FEMSetup`, install/load the extension, expose CAESES design variables with bounds, export an FSC, and update design points in Workbench so CAESES regenerates geometry in the background. The docs also state scope export should use `exportSat` for color/named-selection transfer, and SpaceClaim should preserve imported colors by disabling SpaceClaim color tones.

Workflow implication: this confirms the intended two-way Workbench parameter update path. It does not mean imported CAD dimensions stay CAESES-parametric inside Ansys; Workbench drives CAESES variables, CAESES regenerates CAD, and Ansys consumes the new file. For our current Fluent path, STEP remains the preferred solver handoff when it gives cleaner geometry/labels, while SAT remains relevant for ACT named-selection behavior.

### TurboGrid App

The help notes a beta CAESES TurboGrid app that transfers blade-modeling data from CAESES to Workbench using TurboGrid files.

Workflow implication: this is worth keeping as a later blade-data transfer experiment, especially if we want NDF/BladeEditor-like flow. It does not solve the immediate open-water marine prop CFD blocker, because our issue is the singular sample propeller tip in the exported solid and the Fluent open-water domain/mesh response, not a TurboGrid turbomachinery passage setup.

## Tip-Smoothing Search Result

Static search of the CAESES Help HTML found no direct documentation for:

- `propellertip`
- `TIP_PARAMETER`
- `setdensehubtip`
- `setradiusatbegin`
- `Max Radius Normalized`
- rounded or smoothed propeller tip commands

This reinforces the current evidence: the visible local help explains where the generic blade and propeller workflow belong, but low-level tip controls must be discovered through CAESES type documentation in the GUI or direct batch probes.

## Industry-Standard Decision

The local CAESES Help supports a CAESES-master, Ansys-solver workflow:

1. Keep propeller geometry parameters in CAESES.
2. Use Workbench/ACT or a controlled headless wrapper to vary CAESES design variables.
3. Export geometry per design and rerun Ansys mesh/CFD gates.
4. Do not rank DOE/RSO rows until the geometry passes topology, mesh, and physical MRF response checks.

The next geometry step remains finite rounded tip reconstruction from CAESES blade section curves or a controlled Ansys Discovery/SpaceClaim repair, not promotion of the failed `TIP_PARAMETER`, `setdensehubtip`, or generic `setradius` controls.
