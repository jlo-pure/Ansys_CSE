# ANSYS CFD-Post CSE Workspace

This project contains CFD-Post session files and helper scripts for compressor and turbine post-processing.

## Main Files

- `CW_8.cse` - compressor wheel CFD-Post report and AI handoff export.
- `TW_7.cse` - turbine wheel CFD-Post report and AI handoff export.
- `tools/check-cse.ps1` - static CSE/embedded Perl sanity checker.
- `tools/run-remote-cse.ps1` - local AI-PC runner that copies CSE files to the CFD PC, runs CFD-Post, and fetches handoff outputs.
- `tools/run-cfdpost-both-local.ps1` - CFD-PC-local runner for use inside the remote `cfd` workspace.
- `tools/analyze-cse-handoff.ps1` - deterministic handoff analyzer that writes `*_ai_recommendation.json/txt` files from CSE JSON output.
- `config/cfd-pipeline.json` - clean host/project/case registry for the new direct-SSH workflow.
- `tools/get-cfd-project-inventory.ps1` - read-only inventory of configured Workbench projects on the CFD host.
- `tools/export-designpoint-log.ps1` - copies and normalizes configured `DesignPointLog.csv` files.
- `tools/run-cfdpost-case.ps1` - config-driven CFD-Post runner for named CSE/result cases.
- `tools/run-workbench-journal.ps1` - direct Workbench journal runner. Use `-DryRun` first; non-dry runs can modify projects.
- `tools/invoke-clean-cfd-pipeline.ps1` - wrapper for inventory, harvest, and optional CFD-Post execution.
- `tools/analyze-vtf-output.ps1` - read-only Vista TF CSV/output analyzer for active compressor meanline projects.

## Working Folders

Local source workspace:

```text
C:\AI_projects\Ansys_CSE
```

CFD host workspace:

```text
C:\Users\ohara\codex_cse_runs\Ansys_CSE
```

ANSYS result/project data remains in:

```text
C:\Users\ohara\OneDrive\Desktop\Ansys
```

Use the ANSYS folders as input/output data locations. Use the Codex CSE workspace for editing scripts and CSE files.

## Basic Checks

Run static checks:

```powershell
.\tools\check-cse.ps1 -Files .\CW_8.cse,.\TW_7.cse
```

Run CFD-Post from the local AI PC through SSH:

```powershell
.\tools\run-remote-cse.ps1 -Mode Both
```

Run CFD-Post directly inside the CFD host workspace:

```powershell
.\tools\run-cfdpost-both-local.ps1 -Mode Both
```

Generate recommendation files from a handoff JSON:

```powershell
.\tools\analyze-cse-handoff.ps1 -HandoffJson .\remote_runs\<run_id>\TW_7_ai_handoff.json
```

Analyze copied Vista TF output files:

```powershell
.\tools\analyze-vtf-output.ps1 -InputDirectory .\harvest\<vtf_copy_dir> -DesignPointLog .\harvest\<vtf_copy_dir>\IE_CW_2_DesignPointLog.csv
```

## Clean CFD Pipeline

The new workflow is direct SSH to `cfd`. It does not use the old relay queue.

Read-only inventory and design-log harvest:

```powershell
.\tools\invoke-clean-cfd-pipeline.ps1
```

Run a configured CFD-Post case:

```powershell
.\tools\run-cfdpost-case.ps1 -CaseKey TW_BASELINE
```

When a Workbench project is open, run CFD-Post from the detached run directory so handoff files and logs do not write into the active project folder:

```powershell
.\tools\run-cfdpost-case.ps1 -CaseKey TW_BASELINE -DetachedWorkDir
```

Run all configured CFD-Post cases, including experimental validation cases:

```powershell
.\tools\run-cfdpost-case.ps1 -All
```

Current `IE_CW_DP71` status: the CSE produces handoff artifacts in metrics-only mode, but the result is still rejected by reliability gates (`HANDOFF_REJECTED_RESULT`). Treat it as a bad setup/result validation case, not a usable optimization point.

Dry-run a Workbench journal dispatch without executing RunWB2:

```powershell
.\tools\run-workbench-journal.ps1 -ProjectKey IE_CW_VTF -JournalPath .\journals\workbench-health-check.wbjn -DryRun
```

Only run Workbench without `-DryRun` when the journal is intended to modify or update the selected project.

## Current Known Baseline

- CFD host: `cfd`
- CFD-Post executable: `C:\Program Files\ANSYS Inc\v252\CFD-Post\bin\cfdpost.exe`
- Workbench executable: `C:\Program Files\ANSYS Inc\v252\Framework\bin\Win64\RunWB2.exe`
- TW test result: `C:\Users\ohara\OneDrive\Desktop\Ansys\TW_files\dp713\TFF\CFX\Turbomachinery Fluid Flow_027.res`
- CW test result: `C:\Users\ohara\OneDrive\Desktop\Ansys\CW_IE_HP_files\dp9894\CFX\CFX\CFX_cw3_125k_001.res`
- Meanline candidate project: `C:\ansys_projects\IE_CW_VTF.wbpj`
- Compressor CSE validation result: `C:\ansys_projects\IE_CW_files\dp71\TFF\CFX\Turbomachinery Fluid Flow_005.res`
- Latest verified state: both CSE files pass static checks. `TW_BASELINE` runs as `CFDPOST_OK` with high trust in detached mode. `CW_BASELINE` runs as `CFDPOST_OK` with medium trust and an aero DOE recommendation. `IE_CW_DP71` generates a handoff but remains rejected by hard setup gates.
- CFD-Post can print fatal `-- ERROR --` messages while returning process exit `0`; runners treat those log signatures as effective exit code `9100`.
