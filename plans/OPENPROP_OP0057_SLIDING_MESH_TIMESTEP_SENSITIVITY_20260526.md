# OpenProp OP0057 Sliding-Mesh Timestep Sensitivity

## Decision

Do not start DOE/RSO. The second-order half-step continuation from 1440 to 1560 degrees keeps climbing and is back above the wall-lobe gate. Endpoint KQ is close to the 1200-degree second-order endpoint, but period mean and wall loading are not repeatable and the 1320-degree low point did not establish a useful periodic baseline. This keeps the model outside an industry-standard periodic/timestep-independent baseline. Stop blind sector extensions and run a setup/physics review focused on the sliding-mesh oscillation before spending more CFD time.

## Key Metrics

| Case | Scheme | dt s | steps | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp | mass imbalance % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hiiter10_1080deg_base | first-order | 0.000992187500 | 160 | 1080.0000 | 0.075241 | 0.078702 | 1.244 | 0.00009684 |
| hiiter10_1200deg_full_dt | first-order | 0.000992187500 | 160 | 1200.0000 | 0.098290 | 0.088153 | 1.730 | 0.00001109 |
| hiiter10_1200deg_half_dt | first-order | 0.000496093750 | 320 | 1200.0000 | 0.092467 | 0.085745 | 1.627 | 0.00000625 |
| hiiter10_1200deg_half_dt_second_order | second-order | 0.000496093750 | 320 | 1200.0000 | 0.089904 | 0.084675 | 1.579 | 0.00002587 |
| hiiter10_1320deg_half_dt_second_order | second-order | 0.000496093750 | 320 | 1320.0000 | 0.064478 | 0.072117 | 1.023 | 0.00000252 |
| hiiter10_1440deg_half_dt_second_order | second-order | 0.000496093750 | 320 | 1440.0000 | 0.084821 | 0.075119 | 1.410 | 0.00005348 |
| hiiter10_1560deg_half_dt_second_order | second-order | 0.000496093750 | 320 | 1560.0000 | 0.092236 | 0.089325 | 1.614 | 0.00001206 |

## Half-Step Delta

- Endpoint absKQ vs full-step 1200 deg: `-5.92%`
- Period mean absKQ vs full-step 1200 deg: `-2.73%`
- Wall-lobe ratio vs full-step 1200 deg: `-5.99%`
- Endpoint absKQ vs 1080 deg base: `22.89%`
- Wall-lobe ratio vs 1080 deg base: `30.78%`

## Second-Order Delta

- Endpoint absKQ vs first-order half-step 1200 deg: `-2.77%`
- Period mean absKQ vs first-order half-step 1200 deg: `-1.25%`
- Wall-lobe ratio vs first-order half-step 1200 deg: `-2.95%`
- Endpoint absKQ vs 1080 deg base: `19.49%`
- Wall-lobe ratio vs 1080 deg base: `26.92%`

## Second-Order 1320 Delta

- Endpoint absKQ vs second-order half-step 1200 deg: `-28.28%`
- Period mean absKQ vs second-order half-step 1200 deg: `-14.83%`
- Wall-lobe ratio vs second-order half-step 1200 deg: `-35.21%`
- Endpoint absKQ vs 1080 deg base: `-14.31%`
- Wall-lobe ratio vs 1080 deg base: `-17.77%`

## Second-Order 1440 Delta

- Endpoint absKQ vs second-order half-step 1320 deg: `31.55%`
- Period mean absKQ vs second-order half-step 1320 deg: `4.16%`
- Wall-lobe ratio vs second-order half-step 1320 deg: `37.83%`
- Endpoint absKQ vs second-order half-step 1200 deg: `-5.65%`
- Wall-lobe ratio vs second-order half-step 1200 deg: `-10.69%`

## Second-Order 1560 Delta

- Endpoint absKQ vs second-order half-step 1440 deg: `8.74%`
- Period mean absKQ vs second-order half-step 1440 deg: `18.91%`
- Wall-lobe ratio vs second-order half-step 1440 deg: `14.51%`
- Endpoint absKQ vs second-order half-step 1200 deg: `2.59%`
- Wall-lobe ratio vs second-order half-step 1200 deg: `2.26%`

## Generated Files

- `plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.csv`
- `plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.json`
- `plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.png` (created)
