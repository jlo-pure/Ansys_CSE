# CAESES 15x23p Baseline Explicit Axis/Flow Reproduction Gate

Generated: 2026-05-28

## Purpose

Before reusing swept/rake changes for DOE or RSO, the accepted non-rake CAESES 15x23p baseline was rebuilt with explicit CAESES shaft-axis handling and explicit Fluent inlet/outlet flow direction. This is the industry-standard reproduction gate: preserve the baseline geometry and operating point, change only the coordinate/flow convention controls, and require the short-smoke coefficient order of magnitude to match the accepted validated baseline before continuing.

Accepted real operating-point baseline:

- Baseline-grid freeze candidate: `pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Fine-grid validation: `pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from150_20260527_1911`
- Accepted coefficient band: `KT=0.168-0.169`, `KQ=0.205-0.207`, `eta0=0.175`

## Geometry And Mesh

- Source STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step`
- `Z -> +X` domain: `openwater_domain_runs\caeses44_baseline_zaxis_to_x_fluidonly_domain_20260528_001`
  - FreeCAD domain build passed.
  - Fluent volume mesh failed: the rotating region did not get cells after tet initialization/intersection warnings.
- `NegativeZ -> +X` domain: `openwater_domain_runs\caeses44_baseline_negzaxis_to_x_fluidonly_domain_20260528_001`
  - FreeCAD domain build passed.
  - Fluent Meshing wrote a two-zone mesh: `pyfluent_step_runs\caeses44_baseline_negzaxis_to_x_fluidonly_fixfh_meshdiag_20260528_001`
  - Mesh: `354354` cells, two cell zones, min OQ about `0.011`, `1476` cells below OQ `0.05`.
  - Solver mesh check initially found one too-small face (`2.139938e-14 m2`) and `363 / 354354` low-OQ cells below `0.023438`.
  - In-memory Fluent repair deleted one zero-area void face and subsequent poor-element report found zero too-small, negative-volume-adjacent, bad-quality-adjacent, or left-handed-interface faces.

Core rule used: `floor(354354 / 60000) = 5`, capped below the shared-host maximum of `12`.

## Flow/Omega Matrix

All four repaired-mesh smokes used:

- Operating point: `outboard_15x23_29mph_1520rpm`
- `VA=12.96416 m/s`
- `|omega|=159.174027781883 rad/s`
- SST, PRESTO pressure, second-order-upwind momentum
- Moving prop wall relative to adjacent rotating zone at zero relative speed
- 25 iterations on 5 cores

| Case | Flow direction | Omega rad/s | Fx N | Mx N m | abs KT | abs KQ | eta0 | Mass imbalance % |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| default +omega | `minus-x-to-plus-x` | `159.174027781883` | `24319.590` | `-1378.781` | `1.801582` | `0.268082` | `1.436591` | `0.000519` |
| reverse +omega | `plus-x-to-minus-x` | `159.174027781883` | `-12798.150` | `715.634` | `0.948080` | `0.139144` | `1.456559` | `0.000601` |
| default -omega | `minus-x-to-plus-x` | `-159.174027781883` | `13592.178` | `-747.105` | `1.006901` | `0.145263` | `1.481766` | `0.000034` |
| reverse -omega | `plus-x-to-minus-x` | `-159.174027781883` | `-23770.978` | `1436.169` | `1.760941` | `0.279240` | `1.348074` | `0.000148` |

## Decision

This reproduction gate fails. No explicit-axis/flow/omega convention returns to the accepted real-op baseline coefficient band. The closest `KT` is `0.948080`, still about `5.6x` the accepted `KT=0.169453`; `KQ` is also not consistently near the accepted `0.207126`.

Do not use the corrected-axis baseline, swept/rake branch, or any DOE/RSO row for ranking yet. The older accepted baseline remains useful as a historical screened result, but it was produced through the older axis assumption and cannot be treated as proof that the corrected CAESES axis/flow workflow is validated.

## Next Step

Return to CAESES/source geometry repair rather than solver tuning:

1. Open and inspect the active visual file: `C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.fdb`.
2. Repair the source propeller construction so the exported STEP has no zero/near-zero tip/root edges and preserves a finite, meshable blade tip/root topology.
3. Re-export the non-rake baseline first, rerun this exact explicit-axis/flow reproduction gate, and require `KT/KQ` to return to the accepted order of magnitude before reapplying rake/skew.
