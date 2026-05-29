# Remaining Dirty Tree Audit - 2026-05-29

## Scope

Read-only audit of the remaining dirty files after these propeller checkpoints:

- `b38eca0 Add propeller CFD gate evidence checkpoint`
- `893ce5b Add propeller workflow automation checkpoint`
- `b365ad5 Add checkpoint hygiene audit`

This audit did not stage, commit, delete, revert, or modify the remaining dirty paths. It only classifies what remains so the next commits can be separated cleanly.

## Status Count Before This Audit File

- Total remaining dirty entries: 325
- Untracked entries: 307
- Modified tracked entries: 16
- Deleted tracked entries: 2

This audit file itself will add one new untracked `plans/` entry until it is staged or committed.

## Remaining Buckets

| Bucket | Count | Recommended handling |
|---|---:|---|
| Compressor/Vista/R4BGD11 plans | 153 | Separate evidence/doc checkpoint, not propeller |
| Compressor/Vista Workbench journals | 92 | Separate journal checkpoint or curate if too noisy |
| Compressor/Vista/R4BGD11 tools | 56 | Separate tooling checkpoint after script checks |
| Shared CSE/CFD pipeline changes | 15 | Separate shared pipeline checkpoint |
| Shared repo/operator docs and config | 3 | Review with CSE relocation and shared pipeline |
| CSE relocation / Vista TF CSE package | 3 | Verify carefully before staging deletes |
| Local reference library | 1 | Do not commit by default |
| Visual artifacts | 1 | Curate or ignore separately |
| Needs manual classification | 1 | `tools/test-cfxpre-load-gtm.ps1` |

## Notable Items

### CSE relocation package

Current status shows:

- `D CW_8.cse`
- `D TW_7.cse`
- `?? CSE_files/`

`CSE_files/` currently contains 5 files:

- `CW_8.cse`
- `TW_7.cse`
- `VistaTFCentrifugalCompressorReport.cse`
- `VistaTF_AutomotiveCW_OutputOverlay_1.cse`
- `README.md`

This is not a pure move of the tracked CSE files. Blob checks differ:

| File | HEAD blob | `CSE_files` blob |
|---|---|---|
| `CW_8.cse` | `ffa572e4ffdc2265f4d9c7146a2b61c73f7c27e8` | `c04c2cb07a29be0a0a9a563f3f5ff5d0d6f236f4` |
| `TW_7.cse` | `727ee4af6b439ddd117918d71357e98c388c4627` | `33803833ff2c3dbf7143576ae0f9484c2694edbb` |

Recommendation: handle this as its own CSE/Vista TF checkpoint only after reviewing the CSE diffs and confirming the top-level deletes are intentional.

### Shared docs/config

Tracked modified:

- `AGENTS.md`
- `README.md`
- `config/cfd-pipeline.json`

`AGENTS.md` has a small CSE alias correction: CW De Haller hard floor changes from `A42` to `A14`, with `A42` described as meanline info. `README.md` is a broad rewrite mixing compressor/R4BGD11, OpenProp, Vista TF, and workfolder maintenance, so it should not be bundled with a narrow CSE move unless intentionally accepted.

### Shared CSE/CFD pipeline changes

Tracked modified:

- `journals/cw_diffuser_proxy_doe_template.wbjn`
- `plans/CW_BASELINE_diffuser_doe_plan.json`
- `plans/CW_BASELINE_diffuser_doe_plan.md`
- `tools/analyze-cse-handoff.ps1`
- `tools/cfd-common.ps1`
- `tools/check-cse.ps1`
- `tools/codex-openai-proxy.js`
- `tools/get-cfd-project-inventory.ps1`
- `tools/run-cfdpost-both-local.ps1`
- `tools/run-cfdpost-case.ps1`
- `tools/run-cfdpost-cse.ps1`
- `tools/run-remote-cse.ps1`
- `tools/run-workbench-journal.ps1`

Recommendation: checkpoint separately after `git diff --check`, CSE static checks, and any PowerShell parser checks that apply.

### Compressor/Vista/R4BGD11 bulk

Most remaining untracked files are compressor/Vista/R4BGD11 evidence and automation:

- `plans/CODEX_TT_*`
- `plans/CODEX_VISTA_*`
- `plans/VISTA_*`
- `plans/CW_*`
- `journals/codex_tt_*`
- `journals/codex_vista_*`
- `journals/create_codex_*`
- `journals/inspect_*`
- DP145/R4BGD11/PyTurboGrid/Vista helper tools

Recommendation: split into at least two commits: reusable tools first, then evidence/journals. Avoid combining these with the CSE relocation unless the README/AGENTS updates require it.

### Local references and visuals

- `resources/` contains the local Ansys PDF library plus CAESES Help. It is useful for local research but should not be committed by default.
- `visuals/` contains visual proof/artifact folders including compressor and OpenProp visuals. Curate specific proof images only if they are needed as durable evidence.

## Suggested Next Commit Order

1. CSE/Vista TF relocation package: `CSE_files/`, top-level `CW_8.cse`/`TW_7.cse` deletes, and the relevant `AGENTS.md`/README portions only after diff review.
2. Shared CSE/CFD pipeline tooling: tracked shared scripts/config/journal changes after static checks.
3. Compressor/Vista/R4BGD11 reusable tools.
4. Compressor/Vista/R4BGD11 evidence plans and journals.
5. Decide whether `resources/` and `visuals/` should be ignored, archived outside Git, or selectively curated.

## Industry-Standard Gate Check

This is source-control hygiene only. It does not change the CFD technical gate: propeller DOE/RSO remains blocked until the baseline physics is reproduced and validated; compressor/R4BGD11 evidence should stay separate from the propeller checkpoint line.
