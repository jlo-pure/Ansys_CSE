# Automotive CSE Project

This folder is the standalone working location for active automotive CFD-Post CSE files. It is separate from the CAESES/OpenProp propeller work in the rest of the repository.

## Active Files

- `CW_8.cse` - compressor wheel report, compact optimizer aliases `A00...A42` (the numbering is **not** contiguous: `A22-A29` and `A43-A89` are intentionally unused/reserved - never renumber to fill the gaps). `A06` is tip-speed Mach `<= 1.25`; `A14` is the De Haller hard floor `>= 0.71`; `A21` is the absolute inlet/outlet mass imbalance in kg/s (INFO); `A41` is the signed margin to the preferred `0.75`; `A42` is meanline info. `A90...A91` are diagnostic-only beta-convention checks and should not be optimized.
- `TW_7.cse` - turbine wheel report, compact optimizer aliases `B00...B49`. Incidence/beta aliases `B16...B20` output numeric degrees, not CFX-Post internal radians; `B47` is the absolute inlet/outlet mass imbalance in kg/s (INFO); `B48` is the blade+hub shaft power and `B49` the power-source spread from the three-surface power cross-check. The `GATE Mass Flow Imbalance LE 0p010` gate (`B02`) is wired into the turbine self-grading engine the same way `CW_8.cse` wires it: caution above `0.010`, hard DOE-reject above `0.050`, with matching trust/health penalties and a `mass-imbalance` fingerprint. The power-balance gate (`B01`) now takes the lowest of three torque surfaces (blade-only / blade+hub / all-walls), matching `CW_8.cse`. The rotor rothalpy check stays `I_le -> I_te` only: a turbine inlet/outlet span crosses the stationary nozzle where rothalpy is not conserved, so CW's inlet/outlet rothalpy companion is intentionally not mirrored here. `B90...B91` are diagnostic-only old-convention checks and should not be optimized.
- `automotive_helpers.cse` - shared Perl table helpers loaded by `CW_8.cse` and `TW_7.cse`. Repository runners set `AUTOMOTIVE_HELPERS_CSE` to an absolute copied path before launching CFD-Post.
- `save\VistaTFCentrifugalCompressorReport.cse` - archived/checkpoint Vista TF compressor report macro and compact optimizer handoff. `VTF 13...15` are hub-row INFO metrics for hub minimum Mach, hub blade-to-blade load magnitude, and hub blade beta maximum.
- `save\VistaTF_AutomotiveCW_OutputOverlay_1.cse` - archived/checkpoint scalar-only Vista TF output-selection overlay.
- `validate-cse-project.ps1` - local validation wrapper for this folder.
- `test_fixtures\*.fixture` - intentionally bad alias-audit regression fixtures. They are not `.cse` files, so generic CSE discovery does not validate them accidentally.

## Workbench Output Parameters (auto-exposed)

`CW_8.cse` and `TW_7.cse` each emit a top-level `PARAMETERIZATION:` block that registers their objective + constraint aliases as CFD-Post **Workbench output parameters** (one `RESPONSE FIELD` per alias, `Method = Expression`). When the report runs inside a Workbench project (CFD-Post Results cell / Design Exploration) the aliases appear in the project **Parameter Set** automatically - no manual right-click "Use as Workbench Output Parameter" per expression. Deployed to the CFD PC **2026-06-16**; GUI-verified that the aliases register.

- `CW_8.cse` exposes `A00`-`A20` (21 = objective + constraints/gates).
- `TW_7.cse` exposes `B00`-`B17` and `B21`-`B26` (24 = objective + constraints/gates).
- INFO trackers (`A21`+, `B18`-`B20`, `B27`+) and the `A90/A91` / `B90/B91` DoNotOptimize diagnostics are intentionally **not** exposed.
- Selection rule = alias role token `OBJ`/`CON`/`GATE`. If you add a new objective/constraint alias in that range, add a matching `RESPONSE FIELD` whose name equals the alias EXPRESSIONS name. Output (result) expressions belong in CFD-Post; input parameters that drive the solve must be set in CFX-Pre instead.
- `check-cse` / `validate-cse-project` recognize `RESPONSE FIELD:` as a CCL block opener (so block-balance stays correct). Live registration into the Parameter Set requires the Workbench context, not headless `-BaselineRun` batch. Mechanism + evidence: `plans\CSE_WB_RESPONSE_FIELDS_20260616.md`, `plans\ANSYS_LOCAL_RESOURCE_INDEX.md` ("Workbench Output Parameters (Response Fields)").

## Fast Validation

Run this from the repo root or from `CSE_files`:

```powershell
powershell -NoProfile -File .\CSE_files\validate-cse-project.ps1
```

(Use plain `powershell -NoProfile -File ...`; `-ExecutionPolicy Bypass` is unnecessary and is rejected by some local command classifiers.)

### Validation flags

| Flag | What it does | When to use |
|---|---|---|
| `-RequirePerl` | Hard-fail if Perl is unavailable so embedded-Perl syntax cannot be silently skipped. | Any embedded-Perl edit; before a production push (push-cse passes it by default). |
| `-SkipVistaTf` | Skip the Vista TF macro regression. | Faster inner loop; used by the push pre-flight. |
| `-SkipAliasFixtureTests` | Skip the intentionally-bad alias-audit fixtures. | Only when isolating live-file checks. Do **not** use in CI. |
| `-SkipCheckCseFixtureTests` | Skip the check-cse static-detector regression fixtures (the D10 detector suite). | Only when isolating live-file checks. Do **not** use in CI. |
| `-WorkspaceHealth` | Also run the OpenProp/r4bgd11 workspace-health gate. | After W-group / Vista-TF-adjacent edits. |
| `-BaselineRun` | Real CFX-Post smoke on `TW_BASELINE` + `CW_BASELINE` (CFD PC), then asserts on the generated handoff JSON (parse/schema/freshness/keys/metric set). | Before declaring baseline-gated work done; requires the CFD PC. |
| `-CaseKey` | Restrict `-BaselineRun` to named cases (e.g. `-CaseKey CW_BASELINE`). | Targeted baseline smoke. |

```powershell
powershell -NoProfile -File .\CSE_files\validate-cse-project.ps1 -RequirePerl       # embedded-Perl edits
powershell -NoProfile -File .\CSE_files\validate-cse-project.ps1 -WorkspaceHealth    # deeper check
powershell -NoProfile -File .\CSE_files\validate-cse-project.ps1 -BaselineRun        # CFX-Post smoke (CFD PC)
```

Note: `-WorkspaceHealth` runs the broader workspace-health gate, which couples CSE validation to the OpenProp/r4bgd11 checks and runs its `cse_static` step **without** `-RequirePerl`. For a Perl-checked CSE-only run, use the default invocation with `-RequirePerl` (above); reserve `-WorkspaceHealth` for full-workspace checks.

The wrapper sets `AUTOMOTIVE_HELPERS_CSE` to the absolute local helper path before validation. It also audits `Axx`/`Bxx` optimizer aliases for duplicate numbers, duplicate referenced expressions, undefined alias targets, duplicate AI metric names, and undefined AI metric expressions, and runs a cross-file contract audit (shared `schema_version`, shared-core AI-metric set, byte-identical export-guard) across `CW_8.cse` and `TW_7.cse`. The alias audit is regression-tested by default against intentionally bad fixtures; use `-SkipAliasFixtureTests` only when isolating live-file checks. The check-cse static detectors are likewise regression-tested by default against the `checkcse_*` fixtures, skippable with `-SkipCheckCseFixtureTests` (only when isolating live-file checks).

## Manual Checks

Equivalent root-level commands:

```powershell
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse, .\CSE_files\automotive_helpers.cse, .\CSE_files\save\VistaTF_AutomotiveCW_OutputOverlay_1.cse
.\tools\test-vista-tf-cse.ps1 -FailOnError
.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError
```

Use `test-vista-tf-cse.ps1` for `save\VistaTFCentrifugalCompressorReport.cse`; it contains runtime Perl patterns that the generic static checker intentionally does not model.

## Manual CFX-Post Loading

Do not create new root-level copies of these files. If loading `CW_8.cse` or `TW_7.cse` manually outside repository automation, either set `AUTOMOTIVE_HELPERS_CSE` to the full path of `automotive_helpers.cse` or copy the helper into the CFX-Post working directory first.

If the helper does not load, the post-readsession guard now **`die()`s immediately** with a clear `FATAL: automotive_helpers.cse did not load ...` message naming the fix (set `AUTOMOTIVE_HELPERS_CSE` or run from `CSE_files`), instead of continuing and failing later with an opaque `Undefined subroutine &CUEPost::sectionRow` parser error. Deployed 2026-06-16. A `Machine`-scope `AUTOMOTIVE_HELPERS_CSE` env var is set on the CFD PC; processes started before it was added (e.g. an already-open Workbench) must be relaunched to inherit it.

Recommended manual environment value (resolve the path dynamically so it works regardless of where the repo is checked out):

```powershell
$env:AUTOMOTIVE_HELPERS_CSE = (Resolve-Path "CSE_files\automotive_helpers.cse").Path -replace "\\","/"
```

## AI handoff contract

The machine-readable product of the report is the AI handoff. When `CW_8.cse` / `TW_7.cse` run, they emit (next to the result, or under `CSE_AI_HANDOFF_DIR` if set):

- `<base>_ai_handoff.json` - the structured handoff (schema below).
- `<base>_ai_handoff.txt` - a short human/agent brief.

A downstream analyzer (`tools\analyze-cse-handoff.ps1`) turns the JSON into `<base>_ai_recommendation.json` + `.txt` (the next-perturbation recommendation the DOE loop imports).

**Consumers must check `schema_version` before reading.** It is currently `"1.5"`.

Schema 1.5 (from 1.4) **removed the dead `status_counts.gate_caution` key** (and its contribution to `status_counts.total`). The status-loop GATE_CAUTION branch it counted was structurally unreachable — the registry y+ max and the caution ceiling were both `$yplusMaxLimit`, so the count was permanently 0. Reachable caution still lives in `reliability_gates[]` (the `$gate_caution_*` power/mass/rothalpy bands), which are unchanged. `status_counts` now carries `fail, warn, pass, gate_fail, gate_ok, not_available, total`.

Schema 1.4 (from 1.3) added a top-level `turbulence_model` field (`"ke"` or `"sst"`) recording which y+ band graded the run. **The y+ convergence grade and the authoritative y+ DOE-blocker now switch on the turbulence model**: KE / wall-function (default — good y+ avg 30-150, max < 300) vs SST / wall-resolved (good y+ max < 2). Both the SST and k-e y+ values stay in the report and JSON regardless; only the grading/blocking threshold changes. Select with the `CSE_TURBULENCE_MODEL` env var (default `ke`).
 `analyze-cse-handoff.ps1` hard-fails on any other version (a renamed/missing key otherwise coerces to 0 and looks authoritative); `get-r4bgd11-next-action.ps1` warns. Bump the accepted version in both consumers and the cross-file contract audit in lockstep with any schema change.

Schema 1.3 (from 1.2) added: per-metric `unit`; a machine-readable `verdict{state,blocking_gates}`; `mesh.case`/`mesh.domain`/`mesh.extraction_valid`; a soft-tier marker (`tier`/`hard_min`) on the compressor De Haller constraint; closed TW key-set holes (`yplus_avg`, `yplus_ke_avg`, `yplus_ke_max`, `le_beta_raw_deg`, `le_beta_corrected_180minus_deg`, `incidence_signed_avg_deg`) and CW `specific_work_jkg`. Breaking changes: unified names `tt_isentropic_efficiency_pct` and `corrected_mass_flow` across both machines; removed TW's duplicate `shaft_power_w`; slimmed `doe_blockers[]` to `{name,action}`; dropped `payload_version`.

### Runtime environment variables

| Variable | Effect |
|---|---|
| `AUTOMOTIVE_HELPERS_CSE` | Absolute path to `automotive_helpers.cse` (the report aborts table output if the helper does not load). |
| `CSE_AI_HANDOFF_DIR` | Directory for the `_ai_handoff.json/.txt` output. Defaults to the result/working directory. |
| `CSE_TURBULENCE_MODEL` | `ke` (default) or `sst` — selects which y+ band grades the run and which y+ exceedance hard-blocks DOE. KE: avg 30-150 / max < 300. SST: max < 2. |
| `CSE_MESH_CASE_NAME` / `CSE_MESH_DOMAIN_NAME` | Override the mesh-probe case/domain names (defaults `Case TFF` / `R1`; a default is announced on stderr). |
| `CSE_DISABLE_OPTIONAL_VISUALS` | Set to `1` to skip optional charts/contours (faster batch runs; skipped items are listed in Auto-Diagnosis). |
| `CSE_DEBUG` | Enable extra stderr tracing. |

### Schema key summary (1.5)

- **Shared core** (both machines, enforced by the cross-file contract audit): `schema_version`, `turbulence_model` (`ke`|`sst`), `created_utc`, `mesh{nodes,elements,case,domain,extraction_valid}`, `verdict{state,blocking_gates}`, `trust{score,grade}`, `doe_fit{include,text}`, `metrics[]` (incl. `mass_flow`, `mass_flow_imbalance`, `cp_jkgk`, `cv_jkgk`, `gamma`, `theta`, `delta`, `power_error`, `rothalpy_error`, `efficiency_cross_check`, `yplus_max`, `bpf_hz`, plus unified `corrected_mass_flow`, `tt_isentropic_efficiency_pct`, `specific_work_jkg`; each metric carries a `unit`), `doe_blockers[{name,action}]`, `reliability_gates[]`, `optimization_strategy[]`, `ranked_action_plan[]`, `fingerprint[]`.
- **Machine-specific**: each machine adds its own metric names (e.g. CW `yplus_breakdown` and the De Haller `tier`/`hard_min` soft-tier markers; TW the beta/incidence degree metrics such as `le_beta_corrected_180minus_deg` and `incidence_signed_avg_deg`). The k-e y+ metrics `yplus_ke_avg`/`yplus_ke_max` are emitted by *both* machines (outside the enforced 15-name shared core), not TW-only.
- **Mesh is null in batch**: `cfdpost -batch` cannot run `CUEPost::runCCL`, so `mesh.nodes`/`mesh.elements` are `null` on every `-BaselineRun` (populated in interactive runs only). Consumers must tolerate null mesh.
- **`verdict.state` is informational**: the HTML banner and external agents may read it, but the in-repo schema-pinned consumers (`analyze-cse-handoff.ps1`, `get-r4bgd11-next-action.ps1`) intentionally derive their own DOE gate from `trust.grade` + `doe_fit.include` + `doe_blockers[]`, treating CAUTION / aero-only failures as still-optimizable. Rewiring a consumer to branch on `verdict.state` would change DOE-loop behavior and is owner-gated.

## Deploy to the CFD PC

`push-cse.ps1` is the one-way, on-demand sync from this folder to the No-Internet CFD PC over SSH. It is the only path to the production CFD PC.

Default file set: `CW_8.cse`, `TW_7.cse`, `automotive_helpers.cse`, `README.md`. `validate-cse-project.ps1` is **not** deployed - it depends on `tools\` and `test_fixtures\` that do not exist on the CFD PC, so **validation is dev-side only**. The Vista TF files in `save\` are archived and are **not** pushed (see "Vista TF" below). Files outside the default set require `-Force` (and a path-qualified name like `save\X` is rejected).

Always dry-run first to see exactly what would happen without touching the remote:

```powershell
powershell -NoProfile -File .\push-cse.ps1 -DryRun
```

Then push for real:

```powershell
powershell -NoProfile -File .\push-cse.ps1
```

What a real run does, in order:

1. **Pre-flight validation** - runs `validate-cse-project.ps1 -SkipVistaTf -RequirePerl` (embedded-Perl check enforced by default; opt out with `-NoRequirePerl`) and aborts the push if it fails (the validator's output is printed on failure). Override with `-SkipValidate` only if you know why.
2. **SSH reachability check** - confirms the remote (`-RemoteHost`, default `cfd`) answers over non-interactive key auth.
3. **Remote-drift check** - compares current remote hashes against the last push manifest (`push_logs\latest.json`); if a file changed on the CFD PC since the last push it warns and requires `-Force` to proceed (so a CFD-PC-side edit is not silently clobbered).
4. **Remote backup** - copies the current remote copies into a timestamped folder under `security_backups` so a bad push is always recoverable. Skip with `-NoBackup` (not recommended).
5. **Transfer** - `scp` each file into place. Nothing is ever deleted on the remote; files not in `-Files` are left untouched.
6. **SHA-256 verify** - every transferred file's local hash must equal its remote hash, or the run throws.
7. **Manifest + prune** - writes `push_logs\push_<stamp>.json` + `latest.json` (commit `latest.json` so the drift baseline survives a dev-box reimage) and prunes remote backups beyond `-KeepBackups` (default 25).

Useful parameters: `-Files CW_8.cse,TW_7.cse` (push a subset of the default set), `-Force` (override drift / push a non-default file), `-KeepBackups N`, `-NoRequirePerl`, `-RemoteDir` / `-RemoteHost` / `-RemoteBackupRoot` (override targets). See the script header for full parameter docs.

### Vista TF validation/push split

The Vista TF files (`save\VistaTFCentrifugalCompressorReport.cse`, `save\VistaTF_AutomotiveCW_OutputOverlay_1.cse`) are archived checkpoints. They are **static-checked** by `validate-cse-project.ps1`, but the push pre-flight runs with `-SkipVistaTf` and the deploy never copies them to the CFD PC - only the active automotive set is deployed. This split is intentional: the Vista TF macros are reference/checkpoint material, not part of the live optimizer loop.
