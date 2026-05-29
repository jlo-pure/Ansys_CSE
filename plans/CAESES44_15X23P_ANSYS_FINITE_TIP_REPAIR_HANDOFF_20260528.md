# CAESES 15x23p Ansys Finite-Tip Repair Handoff

Generated: 2026-05-28

## Verdict

`HANDOFF_PACKAGED_NOT_REPAIRED`

The CAESES 4.4 section-curve reconstruction evidence is now packaged for an Ansys Discovery or SpaceClaim finite-tip repair pass. This is a CAD repair handoff only: no repaired propeller STEP exists yet, and the standalone cap preview is not a CFD candidate.

## Package

- Local package: `C:\AI_projects\Ansys_CSE\review_projects\caeses44_finite_tip_ansys_repair_handoff_20260528_001`
- CFD-host package: `C:\ansys_projects\caeses44_finite_tip_ansys_repair_handoff_20260528_001`
- Operator README: `operator\README_FINITE_TIP_REPAIR.md`
- Optional Script Editor probe: `operator\discovery_spaceclaim_import_reference.py`
- Manifest: `manifest.json`
- Remote validation: `remote_stage_validation.json`
- Repaired-step gate command: `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-finite-tip-repair-gate.ps1`
- Current repaired-step gate report: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_FINITE_TIP_REPAIRED_TOPOLOGY_GATE_20260528.md`

## Included Geometry

- `geometry\baseline_caeses_15x23p_prop.step`: current baseline CAESES 15x23p propeller STEP with the singular tip still present.
- `geometry\tip_section_curves_reference.step`: closed inboard tip section loops extracted from all three blades.
- `geometry\finite_tip_cap_preview_reference.step`: valid standalone finite terminal-loop cap preview at `offset=1.0 mm`, `terminalBackoff=0.05 mm`, `terminalScale=0.6`; reference only.

## Remote Stage Validation

- `fileCount=13`
- `hasBaselineStep=true`
- `hasSectionCurves=true`
- `hasCapPreview=true`
- `hasReadme=true`
- `repairedStepExists=false`

Expected repaired output:

`C:\ansys_projects\caeses44_finite_tip_ansys_repair_handoff_20260528_001\geometry\caeses44_15x23p_finite_tip_repaired_prop.step`

The repaired-step gate has already been run once and correctly reports `WAITING_FOR_REPAIRED_STEP`, because the repaired STEP has not been exported yet.

## Industry-Standard Decision

Use Ansys Discovery/SpaceClaim as a CAD-native repair gate, not as a shortcut around validation. The repaired propeller must preserve the original blade envelope and replace only the singular collapsed tip regions with finite rounded/lofted caps. After export, rerun topology, open-water domain, mesh, and real-operating-point MRF smoke gates before considering DOE/RSO.

Do not mesh the standalone cap preview and do not continue with downstream radial-trim/local-cap variants, because those have already shown that topology/mesh success alone can destroy loading.

## Next Gate

1. Open the CFD-host package in Discovery or SpaceClaim.
2. Repair each singular blade tip using the reference section curves and cap preview.
3. Export `geometry\caeses44_15x23p_finite_tip_repaired_prop.step`.
4. Run `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-finite-tip-repair-gate.ps1`.
5. If the topology gate passes, run the domain/mesh/MRF checks.

No GUI sessions were opened or closed by this handoff step.
