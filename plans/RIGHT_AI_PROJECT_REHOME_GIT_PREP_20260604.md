# Right AI PC project rehome / Git prep - 2026-06-04

## Current inventory

- Active Git repo: `C:\AI_projects\Ansys_CSE`
- Active branch: `codex/cse-helper-refinements-20260529`
- Git remote: none configured
- Git identity: `Codex <codex@local>`
- Current status scale: `22` modified tracked paths and `562` untracked paths
- `C:\AI_projects\openprop` is not a Git repo. It is a companion/status workspace that points heavily into `C:\AI_projects\Ansys_CSE`.

## Size findings

Do not blindly move the whole tree into a new Git root. The active project already lives under the right top-level root, but it includes very large generated artifacts:

| Path | Approx size |
| --- | ---: |
| `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs` | 61.4 GB |
| `C:\AI_projects\Ansys_CSE\pyfluent_step_runs` | 30.9 GB |
| `C:\AI_projects\Ansys_CSE\backup` | 10.8 GB |
| `C:\AI_projects\Ansys_CSE\resources` | 2.4 GB |
| `C:\AI_projects\Ansys_CSE\workbench_runs` | 1.3 GB |
| `C:\AI_projects\Ansys_CSE\caeses_runs` | 1.0 GB |
| `C:\AI_projects\openprop\OpenProp_v334` | 0.6 GB |

Also remove or relocate unrelated non-project media from `C:\AI_projects` before calling that root clean.

## Recommended target layout

Use a split layout instead of one giant Git repository:

```text
C:\AI_projects\ansys-prop-cfd\        # Git repo: source, scripts, config templates, docs, small gate summaries
C:\AI_artifacts\ansys-prop-cfd\       # Heavy generated runs, case/data/mesh files, screenshots, backups
C:\AI_reference\ansys\                # Local PDF/reference library, not Git-tracked
C:\ansys_projects\...                 # Workbench/CAESES/Fluent project working folders
```

If keeping the existing name is preferable, `C:\AI_projects\Ansys_CSE` can remain the repo root and still follow the same source/artifact split.

## Git policy

Track:

- `tools/`
- `config/` templates and non-secret defaults
- `plans/` curated handoff/status/gate summaries
- `CSE_files/`
- small source fixtures that are needed by tests
- selected small geometry or parameter manifests when they are the source of truth

Do not track by default:

- Fluent/Workbench/CAESES generated run roots
- `*.cas.h5`, `*.dat.h5`, `*.msh.h5`, `*.res`, `*.def`, `*.agdb`, `*.pmdb`
- large backup folders
- PDF/manual reference libraries
- screenshots except intentionally curated proof images
- credentials, machine-specific SSH/auth files, or license data

Use Git LFS only if we deliberately decide to version binary source geometry such as `.fdb`, `.step`, `.sat`, `.wbpj`, or `.agdb`. Otherwise keep those in artifact/reference storage and track a manifest with path, timestamp, and checksum.

## Rehome procedure

1. Close CAESES, Workbench, Fluent, and any process holding project files.
2. Do not touch the left CFD PC and do not reboot it.
3. Create a copy-first backup of the current repo and companion `openprop` folder.
4. Build a migration manifest that maps source, artifact, and reference folders.
5. Create the clean target repo folder.
6. Copy source/docs/config first, excluding generated run roots.
7. Copy selected large artifacts to `C:\AI_artifacts\ansys-prop-cfd`.
8. Add or update `.gitignore` before staging.
9. Run local health checks from the new path.
10. Stage source and curated summaries in small commits.
11. Only after validation, retire the old folder or leave it as a dated archive.

## Immediate next action

Prepared:

- Dry-run summary helper: `C:\AI_projects\Ansys_CSE\tools\build-right-ai-project-rehome-dryrun.ps1`
- Copy-first migration runner: `C:\AI_projects\Ansys_CSE\tools\invoke-right-ai-project-rehome.ps1`

Verified behavior:

- Default mode is dry-run only.
- JSON manifest mode is available with `-AsJson`.
- The proposed target `C:\AI_projects\ansys-prop-cfd` was not created by dry-run or JSON dry-run.
- Parser check passed for both PowerShell scripts with `0` parse errors.
- Git initialization is part of the execute path by default; use `-SkipGitInit` only if a Git repo should not be initialized.

Review the dry-run output before any actual filesystem relocation. The first real execution should be copy-first and should not delete or move the existing project.
