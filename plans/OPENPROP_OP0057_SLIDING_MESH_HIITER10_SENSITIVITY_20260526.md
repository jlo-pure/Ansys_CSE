# OpenProp OP0057 Sliding-Mesh High-Iteration Sensitivity

## Decision

Do not start DOE/RSO. The 1080-degree checkpoint briefly dropped the wall-lobe ratio below the provisional 1.25 gate, but the matching 1200-degree sector rebounded to high KQ and a 1.73x wall-lobe ratio. This rejects the current first-order 10-iteration transient as a periodic design-exploration baseline. Next gate is timestep/order sensitivity from the 1080-degree checkpoint, starting with a smaller exact sector timestep or second-order transient after a conservative restart.

## Key Metrics

| Case | Max iter/step | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp | mass imbalance % |
|---|---:|---:|---:|---:|---:|---:|
| phase_locked_840deg_5iter | 5 | 840.0000 | 0.086478 | 0.079615 | 1.480 | 0.00024022 |
| hiiter10_960deg | 10 | 960.0000 | 0.079697 | 0.075309 | 1.322 | 0.00000158 |
| hiiter10_1080deg | 10 | 1080.0000 | 0.075241 | 0.078702 | 1.244 | 0.00009684 |
| hiiter10_1200deg | 10 | 1200.0000 | 0.098290 | 0.088153 | 1.730 | 0.00001109 |

## 960-Degree Delta Versus 840-Degree 5-Iteration High Point

- Endpoint absKQ: `-7.84%`
- Period mean absKQ: `-5.41%`
- Wall-lobe ratio: `-10.71%`
- Endpoint mass imbalance: `-99.34%`

## 1080-Degree Delta Versus 960-Degree 10-Iteration Sector

- Endpoint absKQ: `-5.59%`
- Period mean absKQ: `4.51%`
- Wall-lobe ratio: `-5.87%`
- Endpoint mass imbalance: `0.00009684%`

## 1200-Degree Delta Versus 1080-Degree 10-Iteration Sector

- Endpoint absKQ: `30.63%`
- Period mean absKQ: `12.01%`
- Wall-lobe ratio: `39.11%`
- Endpoint mass imbalance: `0.00001109%`

## Generated Files

- `plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.csv`
- `plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.json`
- `plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.png` (created)
