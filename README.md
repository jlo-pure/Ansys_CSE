# ANSYS CFD-Post CSE Workspace

This project contains CFD-Post session files and helper scripts for compressor and turbine post-processing.

## Main Files

- `CW_8.cse` - compressor wheel CFD-Post report and AI handoff export.
- `TW_7.cse` - turbine wheel CFD-Post report and AI handoff export.
- `tools/check-cse.ps1` - static CSE/embedded Perl sanity checker.
- `tools/run-remote-cse.ps1` - local AI-PC runner that copies CSE files to the CFD PC, runs CFD-Post, and fetches handoff outputs.
- `tools/run-cfdpost-both-local.ps1` - CFD-PC-local runner for use inside the remote `cfd` workspace.
- `tools/analyze-cse-handoff.ps1` - deterministic handoff analyzer that writes `*_ai_recommendation.json/txt` files from CSE JSON output.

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

## Current Known Baseline

- CFD host: `cfd`
- CFD-Post executable: `C:\Program Files\ANSYS Inc\v252\CFD-Post\bin\cfdpost.exe`
- TW test result: `C:\Users\ohara\OneDrive\Desktop\Ansys\TW_files\dp710\TFF\CFX\Turbomachinery Fluid Flow_026.res`
- CW test result: `C:\Users\ohara\OneDrive\Desktop\Ansys\CW_IE_HP_files\dp9894\CFX\CFX\CFX_cw3_125k_001.res`
- Latest verified state: both CSE files pass static checks and run in CFD-Post with exit code `0`.
