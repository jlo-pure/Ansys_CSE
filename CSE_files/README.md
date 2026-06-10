# Automotive CSE Project

This folder is the standalone working location for active automotive CFD-Post CSE files. It is separate from the CAESES/OpenProp propeller work in the rest of the repository.

## Active Files

- `CW_8.cse` - compressor wheel report, compact optimizer aliases `A00...A42`. `A06` is tip-speed Mach `<= 1.25`; `A14` is the De Haller hard floor `>= 0.71`; `A21` is the absolute inlet/outlet mass imbalance in kg/s (INFO); `A41` is the signed margin to the preferred `0.75`; `A42` is meanline info. `A90...A91` are diagnostic-only beta-convention checks and should not be optimized.
- `TW_7.cse` - turbine wheel report, compact optimizer aliases `B00...B49`. Incidence/beta aliases `B16...B20` output numeric degrees, not CFX-Post internal radians; `B47` is the absolute inlet/outlet mass imbalance in kg/s (INFO); `B48` is the blade+hub shaft power and `B49` the power-source spread from the three-surface power cross-check. The `GATE Mass Flow Imbalance LE 0p010` gate (`B02`) is wired into the turbine self-grading engine the same way `CW_8.cse` wires it: caution above `0.010`, hard DOE-reject above `0.050`, with matching trust/health penalties and a `mass-imbalance` fingerprint. The power-balance gate (`B01`) now takes the lowest of three torque surfaces (blade-only / blade+hub / all-walls), matching `CW_8.cse`. The rotor rothalpy check stays `I_le -> I_te` only: a turbine inlet/outlet span crosses the stationary nozzle where rothalpy is not conserved, so CW's inlet/outlet rothalpy companion is intentionally not mirrored here. `B90...B91` are diagnostic-only old-convention checks and should not be optimized.
- `automotive_helpers.cse` - shared Perl table helpers loaded by `CW_8.cse` and `TW_7.cse`. Repository runners set `AUTOMOTIVE_HELPERS_CSE` to an absolute copied path before launching CFD-Post.
- `save\VistaTFCentrifugalCompressorReport.cse` - archived/checkpoint Vista TF compressor report macro and compact optimizer handoff. `VTF 13...15` are hub-row INFO metrics for hub minimum Mach, hub blade-to-blade load magnitude, and hub blade beta maximum.
- `save\VistaTF_AutomotiveCW_OutputOverlay_1.cse` - archived/checkpoint scalar-only Vista TF output-selection overlay.
- `validate-cse-project.ps1` - local validation wrapper for this folder.
- `test_fixtures\*.fixture` - intentionally bad alias-audit regression fixtures. They are not `.cse` files, so generic CSE discovery does not validate them accidentally.

## Fast Validation

Run this from the repo root or from `CSE_files`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1
```

For a deeper check:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1 -WorkspaceHealth
```

For a real CFX-Post baseline smoke on the configured `TW_BASELINE` and `CW_BASELINE` cases:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1 -BaselineRun
```

The wrapper sets `AUTOMOTIVE_HELPERS_CSE` to the absolute local helper path before validation. It also audits `Axx`/`Bxx` optimizer aliases for duplicate numbers, duplicate referenced expressions, undefined alias targets, duplicate AI metric names, and undefined AI metric expressions. The alias audit is regression-tested by default against intentionally bad fixtures; use `-SkipAliasFixtureTests` only when isolating live-file checks.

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

Recommended manual environment value:

```powershell
$env:AUTOMOTIVE_HELPERS_CSE = "C:/AI_projects/Ansys_CSE/CSE_files/automotive_helpers.cse"
```
