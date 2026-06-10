# CAESES44 Current Branch Workbench Output Converter Gate - 2026-05-31

Status: `CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_READY_BLOCKED_BY_REJECTED_PREVIEW_ROW`

## Source

- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current branch status: `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE`
- Current source evidence fresh: `False`
- Wrapper: `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-workbench-output-converter.ps1`
- Converter: `C:\AI_projects\Ansys_CSE\tools\convert-caeses44-current-branch-mrf-to-workbench-outputs.py`
- Preview output: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531`
- Preview row: `rejected` - missing converged MRF summary; current CAESES source evidence is not fresh; eta0 > 1.0 or eta0 <= 0.0; KQ <= 0; mass imbalance > 0.5%; load flatness > 2%; missing y+ metrics

## Commands

- Preview: `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-workbench-output-converter.ps1 -DesignPointId DP_PENDING_CONVERGED_MRF -OutputDir C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531 -AllowRejected -PassThru`
- Release: `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-workbench-output-converter.ps1 -MrfSummary <converged_openprop_pyfluent_mrf_summary.json> -DesignPointId <workbench_design_point_id> -OutputDir <workbench_output_row_dir> -PassThru`

## Wrapper Checks

| Check | Result |
|---|---|
| `wrapperExists` | `PASS` |
| `converterExists` | `PASS` |
| `requiresExistingMrfSummaryWhenProvided` | `PASS` |
| `supportsRejectedPreviewRows` | `PASS` |
| `blocksRejectedRowsByDefault` | `PASS` |
| `returnsWorkbenchImportReadiness` | `PASS` |
| `returnsDoeRsoReadiness` | `PASS` |
| `converterWritesWorkbenchOutputs` | `PASS` |
| `converterRejectsUnphysicalEta` | `PASS` |
| `converterKeepsGearcaseSeparate` | `PASS` |

## Hard Stops

| Name | Condition | Effect |
|---|---|---|
| `missing_mrf_summary` | No MRF summary path is provided for a release run, or the supplied path does not exist. | Wrapper cannot release Workbench import unless the converter emits rowStatus=accepted. |
| `rejected_output_row` | workbench_outputs.json row.rowStatus is rejected and -AllowRejected is not set. | Stop before DesignXplorer, optiSLang, or RSO sees the row. |
| `gearcase_wall_contamination` | gearcase_wall is absent or included in prop-only KT/KQ/eta or shaft torque surfaces. | Reject output row and keep installed-load accounting separate. |
| `unphysical_or_unsettled_solution` | eta0 > 1, KQ <= 0, mass imbalance > 0.5%, load flatness > 2%, or y+ evidence missing. | Reject output row as invalid CFD evidence. |

## Output Files

- `workbench_outputs.csv`
- `workbench_outputs.json`
- `prop_load_history.csv`
- `gearcase_load_history.csv`
- `quality_history.csv`

## Industry-Standard Sanity Check

Treat Workbench output import as a release gate, not a formatting step: only accepted, converged, physically possible, separated-load rows may enter DesignXplorer/optiSLang/RSO.

## References

- `PyFluent force monitors`: https://fluent.docs.pyansys.com/version/stable/api/solver/tui/solve/monitors/force/force_contents.html - Fluent exposes force and moment monitors, including coefficient and moment monitor setup.
- `Fluent Report Definitions`: https://storage.ansys.com/mbu-assets/exombu/fluent/SolMonitor/Using%20Report%20Definitions%20for%20Solution%20Monitoring%20in%20Fluent.pdf - Report Definitions compute and write force, moment, surface, volume, flux, and expression quantities.
- `Ansys Design Exploration`: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html - DesignXplorer uses parameters, DOE, optimization methods, and response surfaces under Workbench.
