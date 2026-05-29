# TurboGrid Mesh Run Audit

Generated: 2026-05-22T09:39:28

This report re-parses saved TurboGrid `.tst` files and compares requested mesh controls against effective persisted controls. Use it before spending another CFX solve.

| Run | Status | Vertex mode | Hub yplus | Shroud yplus | Shroud-tip yplus | Blade yplus | Edge BL method | TE cutoff | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r4bgd11_outlet_ext_r50_yplus45_re2e6_20260522_0946 | unstuck_requested_controls | y+ | 63.8328 | 63.8328 | 63.8328 | Main Blade:70.6921, Splitter Blade 1:62... | Main Blade Boundary Layer Control:, Spl... | 1.6 | 9 |
| r4bgd11_ke_vertexmode_yplus45_re2e6_tecut16_tipggi_v1_20260522_0636 | unstuck_requested_controls | y+ | 63.8374 | 63.8374 | 63.8374 | Main Blade:70.7061, Splitter Blade 1:62... | Main Blade Boundary Layer Control:, Spl... | 1.6 | 9 |
| r4bgd11_ke_vertexmode_yplus45_tecut16_tipggi_v1_20260522_0626 | unstuck_requested_controls, ke_wall_function_low_first_layer | y+ | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:26... | Main Blade Boundary Layer Control:, Spl... | 1.6 | 9 |
| r4bgd11_ke_y45_tecut16_tip35_v1_20260522_0530 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:26... | Main Blade Boundary Layer Control:, Spl... | 1.6 | 7 |
| r4bgd11_ke_tecut22_wallup_v1_20260522_0509 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:26... | Main Blade Boundary Layer Control:, Spl... | 2.2 | 7 |
| r4bgd11_ke_tecut_tipggi_v1_20260522_0445 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:26... | Main Blade Boundary Layer Control:, Spl... | 1.6 | 8 |
| r4bgd11_ke_absdist_tipfac045_20260522_050500 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:33... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 7 |
| r4bgd11_ke_absdist_noconst_h0045_s0025_b0008_t0008_20260522_044000 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 33.5388 | 33.5388 | 33.5388 | Main Blade:35.0196, Splitter Blade 1:33... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 7 |
| r4bgd11_ke_absdist_single_h0045_s0025_b0008_t0008_20260522_043000 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 15.4175 | 15.4175 | 15.4175 | Main Blade:18.1936, Splitter Blade 1:18... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 7 |
| r4bgd11_ke_absdist_valid_h0045_s0025_b0008_t0008_20260522_042000 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 15.4175 | 15.4175 | 15.4175 | Main Blade:18.1936, Splitter Blade 1:18... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 8 |
| r4bgd11_ke_absdist_quoted_h0045_s0025_b0008_t0008_20260522_040000 | missing_state_file |  |  |  |  |  |  |  | 4 |
| r4bgd11_ke_absdist_postunsuspend_h0045_s0025_b0008_t0008_20260522_035000 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 15.4175 | 15.4175 | 15.4175 | Main Blade:18.1936, Splitter Blade 1:18... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 8 |
| r4bgd11_ke_absdist_h0045_s0025_b0008_t0008_20260522_034000 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 15.4175 | 15.4175 | 15.4175 | Main Blade:18.1936, Splitter Blade 1:18... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 8 |
| r4bgd11_ke_yplus75_bl5_edge9_20260522_024200 | unstuck_requested_controls, ke_wall_function_low_first_layer | Normalized | 15.4175 | 15.4175 | 15.4175 | Main Blade:18.1936, Splitter Blade 1:18... | Main Blade Boundary Layer Control:, Spl... | 1.0 | 5 |
| r4bgd11_ke_yplus_mixed_h400_s120_b45_t45_20260522_031200 | missing_state_file |  |  |  |  |  |  |  | 4 |
| r4bgd11_ke_yplus75_bl5_edge9_20260522_023700 | missing_state_file |  |  |  |  |  |  |  | 4 |

Key interpretation:

- `unstuck_requested_controls` means at least one requested mesh input did not persist in the saved `.tst`.
- `ke_wall_function_low_first_layer` means at least one effective first-layer yplus proxy is below 30, so the mesh is suspect for high-Re k-epsilon screening.
- `settings_persisted` means this audit did not find a requested/effective mismatch; solver validity still needs CSE wall, conservation, and scalar gates.
