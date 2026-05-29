# Git Cleanup Checkpoint Audit - 2026-05-29

## Scope

This audit responds to `plans/NEXT_AGENT_HANDOFF_20260529.md` P4. The goal is to make the worktree checkpointable without mixing unrelated compressor/Vista TF work with the active CAESES/OpenProp marine propeller work.

## Current Git State

- Branch: `master`
- HEAD: `3dace2b Add Vista TF output analyzer`
- Tracked modified files before cleanup: 16
- Expanded status entries before `.gitignore` cleanup: 4552
- Expanded status entries after `.gitignore` cleanup: 1364
- Normal status entries after `.gitignore` cleanup: 805

The handoff mentioned a malformed `.gitignore` bare `*.` entry. The current file did not contain that entry at audit time; line 25 was `~$*`. The practical issue was that generated run/cache roots were no longer ignored or were never added.

## Applied Hygiene Fix

Updated `.gitignore` to ignore generated/run/cache output roots only:

- Restored generated roots: `inventory/`, `harvest/`, `workbench_runs/`
- Added propeller/CAESES/Fluent/TurboGrid run roots: `caeses_runs/`, `openwater_domain_runs/`, `pyfluent_*_runs/`, `turbogrid_*_runs/`
- Added compressor generated solve/build roots: `cfx/`, `cfx_build_runs/`, `cfx_solve_runs/`
- Added local cache/archive roots: `scratch/`, `review_projects/`, `.codex_deps/`, `__pycache__/`, `*.pyc`

No source files, plans, configs, journals, or reference resources were ignored.

## Remaining Status Shape

Top-level status entries after ignore cleanup:

| Area | Count | Notes |
|---|---:|---|
| `plans/` | 525 | Mixed propeller, compressor, Vista TF, and handoff/audit reports |
| `tools/` | 173 | Mixed propeller automation, compressor automation, probes, and tests |
| `journals/` | 96 | Mostly Workbench journal/probe files |
| `config/` | 2 | Includes OpenProp operating-point config plus tracked CFD config edit |
| top-level CSE/docs | 6 | Tracked compressor CSE/README changes plus untracked Vista TF files |
| `resources/`, `visuals/` | 2 | Reference/docs and visual artifacts; not ignored by this audit |

Approximate source grouping from filename prefixes:

- Propeller/CAESES/OpenProp plans: 369
- Propeller/CAESES/OpenProp tools: 107
- Compressor/Vista/R4BGD11 plans/tools/journals: 267

These counts show why one large commit would be risky. The worktree contains multiple projects and both generated evidence and reusable source.

## Recommended Checkpoint Split

Commit 1 - repository hygiene:

- `.gitignore`
- `plans/GIT_CLEANUP_CHECKPOINT_AUDIT_20260529.md`

Commit 2 - propeller workflow source and authoritative docs:

- `AGENTS.md`
- `config/openprop-operating-points.json`
- CAESES/OpenProp tools that are intended to be reusable, not one-off run output
- current propeller plans that define gates, accepted baseline state, and next action
- avoid adding `pyfluent_*_runs/`, `caeses_runs/`, `workbench_runs/`, or mesh/case/data artifacts

Commit 3 - compressor/Vista TF work:

- tracked compressor CSE files and compressor journals/plans/tools
- Vista TF report CSE and related tests/docs, if those are intentional

Do not commit `resources/` unless the repo is expected to carry the 2.4 GB local reference library. It is useful locally, but it is not normal source control content unless explicitly accepted.

## Industry-Standard Gate Check

This cleanup supports the CFD workflow rather than changing it. The next physics step remains unchanged: do not run DOE/RSO until the fixed-geometry baseline reproduces the accepted real operating point coefficient band and passes mesh/convergence checks. Checkpointing now is useful because it preserves the audit trail before further CAESES tip/root geometry work.

## Next Action

Stage and commit the hygiene checkpoint first, then separately review the propeller source/doc list before creating the propeller checkpoint. Do not stage compressor/Vista TF changes into the propeller commit.
