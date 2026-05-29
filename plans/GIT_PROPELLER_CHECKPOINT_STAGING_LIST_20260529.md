# Propeller Checkpoint Staging List - 2026-05-29

## Purpose

Build a propeller-only checkpoint without staging unrelated compressor, Vista TF, R4BGD11, generated run, reference-library, or visual artifact files.

This list was built from the current `git status` after hygiene commit `b365ad5 Add checkpoint hygiene audit`.

## Current Candidate Count

The propeller pathspec set below currently selects 482 files:

| Group | Count | Use |
|---|---:|---|
| `plans/` | 369 | CAESES/OpenProp evidence, gates, handoffs, and operating-point docs |
| `tools/` | 108 | CAESES/OpenProp reusable automation and probes |
| `journals/` | 3 | CAESES ACT/Workbench probe journals |
| `AGENTS.md` | 1 | Repo operator instructions including active propeller workflow |
| `config/` | 1 | OpenProp/propeller operating-point config |

These counts do not include this staging-list file. If included, the propeller checkpoint will add one more `plans/` file.

## Stage Group A - Propeller Source And Operator Files

Stage these first for the source/doc checkpoint:

```powershell
git add -- `
  AGENTS.md `
  config/openprop-operating-points.json `
  journals/probe_caeses44_act_saved_project_update.wbjn `
  journals/probe_caeses44_act_template.wbjn `
  journals/probe_caeses44_parameter_api.wbjn `
  plans/GIT_PROPELLER_CHECKPOINT_STAGING_LIST_20260529.md `
  ":(glob)tools/build-caeses44-*" `
  ":(glob)tools/invoke-caeses44-*" `
  tools/caeses44-propeller-ansys-act.fsc `
  ":(glob)tools/build-openprop-*" `
  ":(glob)tools/invoke-openprop-*" `
  ":(glob)tools/run-openprop-*" `
  ":(glob)tools/test-openprop-*" `
  ":(glob)tools/sync-openprop-*" `
  ":(glob)tools/probe-openprop-*" `
  tools/get-openprop-fluent-core-count.ps1 `
  tools/inspect-fluent-surface-mesh-h5.py `
  tools/invoke-caeses-step-zone-metrics.ps1 `
  tools/run-caeses-step-zone-metrics.py
```

## Stage Group B - Propeller Evidence And Handoff Plans

Stage these as a second propeller evidence checkpoint, or together with Group A if a single larger propeller checkpoint is acceptable:

```powershell
git add -- `
  ":(glob)plans/CAESES44_*" `
  ":(glob)plans/CAESES44_NATIVE_*" `
  plans/CAESES_HELP_PROP_WORKFLOW_REVIEW_20260528.md `
  ":(glob)plans/OPENPROP_*" `
  plans/ANSYS_LOCAL_RESOURCES_PROP_WORKFLOW_REVIEW_20260528.md `
  plans/ANSYS_LOCAL_RESOURCE_INDEX.md `
  plans/NEXT_AGENT_HANDOFF_20260529.md
```

## Explicitly Excluded From Propeller Checkpoint

Do not stage these in the propeller checkpoint:

- `CW_8.cse`, `TW_7.cse`, and `CSE_files/` - current status shows CSE file movement/deletion outside propeller scope.
- `README.md` - current diff is mostly compressor/R4BGD11 plus broad repo workflow; it should be a separate documentation commit.
- `config/cfd-pipeline.json` - shared compressor/CFD config, not propeller-specific.
- `journals/codex_tt_*`, `journals/create_codex_*`, `journals/inspect_*`, `journals/codex_vista_*` - compressor/Vista/Workbench probe journals.
- `plans/CODEX_TT_*`, `plans/VISTA_*`, `plans/CW_*` - compressor/Vista evidence.
- `tools/build-dp145-*`, `tools/invoke-dp145-*`, `tools/run-dp145-*`, `tools/*r4bgd11*`, `tools/*vista*`, `tools/audit-bladegen-*`, `tools/probe-pyturbogrid-*`, `tools/invoke-pyturbogrid-*`, `tools/plot-bladegen-*` - compressor/TurboGrid/Vista tooling.
- `resources/` - local Ansys/CAESES reference library, useful locally but not normal source control content.
- `visuals/` - image artifacts, not source unless a specific visual proof is intentionally curated.
- Ignored generated roots such as `caeses_runs/`, `pyfluent_*_runs/`, `workbench_runs/`, `cfx_*`, `scratch/`, and `review_projects/`.

## Pre-Commit Verification

After staging Group A, or Group A plus Group B, run:

```powershell
git diff --cached --name-only | Select-String -Pattern '(^|/)(pyfluent|caeses_runs|workbench_runs|cfx|resources|visuals|CSE_files|CODEX_TT|VISTA|CW_|TW_|codex_tt)'
git diff --cached --check
```

The first command should return no rows for a propeller-only checkpoint.

## Recommended Commit Sequence

1. Commit Group A as source/operator tooling:
   `git commit -m "Add propeller workflow automation checkpoint"`
2. Commit Group B as evidence and handoff docs:
   `git commit -m "Add propeller CFD gate evidence checkpoint"`
3. Leave compressor/Vista/R4BGD11 status untouched for a later dedicated checkpoint.

## Industry-Standard Gate Check

This is a repository checkpoint only. It does not change the technical gate: do not start DOE/RSO until the CAESES/OpenProp propeller baseline reproduces the accepted real operating-point coefficient band with valid geometry, mesh quality, y+, convergence, and grid-sensitivity evidence.
