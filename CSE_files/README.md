# CSE Files

This folder is the canonical working location for active automotive CFD-Post CSE files:

- `CW_8.cse` - compressor wheel report, compact optimizer aliases `A00...A42`. `A06` is tip-speed Mach `<= 1.25`; `A14` is the De Haller hard floor `>= 0.71`; `A41` is the signed margin to the preferred `0.75`; `A42` is meanline info.
- `TW_7.cse` - turbine wheel report, compact optimizer aliases `B00...B46`. Incidence/beta aliases `B16...B20` output numeric degrees, not CFX-Post internal radians.
- `VistaTFCentrifugalCompressorReport.cse` - self-running Vista TF compressor report macro and compact optimizer handoff.
- `VistaTF_AutomotiveCW_OutputOverlay_1.cse` - scalar-only Vista TF output-selection overlay.

Use these paths in checks and automation:

```powershell
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse, .\CSE_files\VistaTF_AutomotiveCW_OutputOverlay_1.cse
.\tools\test-vista-tf-cse.ps1 -FailOnError
.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError
```

Do not create new root-level copies of these files. If a temporary GUI/manual copy is needed, keep it outside the repo or archive it under `backup\`.
