# CSE Files

This folder is the canonical working location for active automotive CFD-Post CSE files:

- `CW_8.cse` - compressor wheel report, compact optimizer aliases `A00...A42`. `A06` is tip-speed Mach `<= 1.25`; `A14` is the De Haller hard floor `>= 0.71`; `A41` is the signed margin to the preferred `0.75`; `A42` is meanline info.
- `TW_7.cse` - turbine wheel report, compact optimizer aliases `B00...B46`. Incidence/beta aliases `B16...B20` output numeric degrees, not CFX-Post internal radians.
- `automotive_helpers.cse` - shared Perl table helpers loaded by `CW_8.cse` and `TW_7.cse`. Repository runners set `AUTOMOTIVE_HELPERS_CSE` to an absolute copied path before launching CFD-Post.
- `VistaTFCentrifugalCompressorReport.cse` - self-running Vista TF compressor report macro and compact optimizer handoff.
- `VistaTF_AutomotiveCW_OutputOverlay_1.cse` - scalar-only Vista TF output-selection overlay.

Use these paths in checks and automation:

```powershell
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse, .\CSE_files\automotive_helpers.cse, .\CSE_files\VistaTF_AutomotiveCW_OutputOverlay_1.cse
.\tools\test-vista-tf-cse.ps1 -FailOnError
.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError
```

Do not create new root-level copies of these files. If loading `CW_8.cse` or `TW_7.cse` manually outside repository automation, either set `AUTOMOTIVE_HELPERS_CSE` to the full path of `automotive_helpers.cse` or copy the helper into the CFX-Post working directory first.
