# DP145 k-epsilon y+ branch

Branch location on CFD host:

`C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_ke_yplus50`

Workbench project:

`C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_ke_yplus50\CODEX_TT_650_67MM_3_DP145_KE_YPLUS50.wbpj`

Purpose:

- Isolated copy of the DP145 clean compressor project for high-Re k-epsilon mesh-control experiments.
- Current clean SST mesh is not k-epsilon-ready: blade and shroud y+ are too low.
- Preferred early-design k-epsilon wall-function target: average y+ 50-100.
- Acceptable screening band: y+ 30-150.
- Reject/caution: local y+ below 30 or high outliers near/above 300.

Generated mesh-control delta:

`cfx\dp145_ke_yplus75_mesh_delta.tst`

Initial target:

- `Vertex Offset Specification Mode = y+`
- hub, shroud, hub-tip, shroud-tip, and blade vertex y+ target: `75`
- `Global Size Factor = 1.15`
- modest expansion-rate increase to `1.2`

Status:

- Direct TurboGrid batch `readstate` successfully applied this delta to a default TurboGrid state and wrote an applied state file.
- Workbench journal introspection did not complete in batch mode, so the next regeneration step should use TurboGrid GUI or a later direct TurboGrid geometry-import batch once the correct geometry-load command is confirmed.
- Do not run a k-epsilon solver comparison until the regenerated mesh passes the CSE y+ gates.
