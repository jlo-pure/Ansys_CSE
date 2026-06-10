# CAESES 15x23P Native Pressure/Frame Audit - 2026-05-29

## Decision

`PRESSURE_FRAME_AUDIT_READABLE_BASIC_STATES_PASS`.

This is a setup audit of the saved Fluent case/data, not a new CFD solve. It keeps the accepted CAESES-native geometry fixed and checks whether Fluent is reading the expected MRF frame, pressure reference, and boundary pressure/velocity state before spending compute on a longer continuation.

## Source

- Audit run: `C:\Users\ohara\codex_cse_runs\openprop_pressure_frame_audit\caeses44_current_branch_large_domain_minus_flow_negative_omega_pressure_frame_audit_negomega_20260602_001`
- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_large_domain_minus_flow_negative_omega_mrf_init100_fastreports_20260602_001\op_0057_mrf_smoke.cas.h5`
- Dynamic pressure at inlet: `83883 Pa`
- Tip speed: `30.323 m/s`
- Tip dynamic pressure: `4.589e+05 Pa`
- Source abs(KT): `1.3007`
- Source abs(KQ): `0.28486`
- Source abs(eta0): `0.97612`

## Setup Checks

| Check | Value |
|---|---:|
| `caseDataReadPass` | `true` |
| `operatingPressureLooksDefaultPa` | `true` |
| `rotatingFrameMotionEnabled` | `true` |
| `rotatingFrameOmegaMatchesRequest` | `true` |
| `solverVelocityFormulation` | `absolute` |
| `absEta0PhysicallyImpossible` | `false` |
| `massFlowReductionInletKgS` | `1.4753e+05` |
| `massFlowReductionOutletKgS` | `-1.491e+05` |

## Boundary Surface State

| Role | Surface | Reduction area m^2 | Field-data area m^2 | X m | p_aw Pa | p05 Pa | p95 Pa | Vx_aw m/s | m_dot approx kg/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `inlet` | `stationary_fluid-solid:1:006` | `11.401` | `3.8018` | `-1.905` | `4.2067e+06` | `-5.3866e+06` | `1.6728e+07` | `12.965` | `-49203` |
| `outlet` | `stationary_fluid-solid:1` | `11.401` | `3.795` | `3.81` | `-4.4601e+05` | `-1.4817e+06` | `0` | `13.421` | `50840` |
| `farfield` | `stationary_fluid-solid:1:005` | `68.405` | `22.792` | `0.9525` | `1.4057e+07` | `6.4906e+06` | `1.8647e+07` | `45.984` | `654.38` |
| `stationaryInterface` | `rotating_fluid-solid-stationary_fluid-solid_3` | `0.71078` | `0.48132` | `3.9623e-07` | `-3.746e+06` | `-4.1565e+06` | `-3.2621e+06` | `-6.1508` | `-128.71` |
| `rotatingInterface` | `rotating_fluid-solid-stationary_fluid-solid_3` | `0.71078` | `0.48132` | `3.9623e-07` | `-3.746e+06` | `-4.1565e+06` | `-3.2621e+06` | `-6.1508` | `-128.71` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid` | `4.8658e-07` | `5.6768e-07` | `0.025718` | `-4.662e+06` | `-4.759e+06` | `-4.5572e+06` | `-3.481` | `-0.00056957` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_1` | `5.334e-07` | `6.223e-07` | `0.024574` | `-4.475e+06` | `-4.5523e+06` | `-4.3992e+06` | `-1.3255` | `-7.9071e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_10` | `1.7372e-06` | `1.5711e-06` | `0.028251` | `-4.1727e+06` | `-4.2576e+06` | `-4.106e+06` | `-3.6116` | `0.00089341` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_100` | `2.3443e-06` | `1.4506e-06` | `0.031142` | `-4.909e+06` | `-5.249e+06` | `-4.5701e+06` | `-6.0955` | `-0.0027169` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_101` | `2.4673e-06` | `1.4062e-06` | `0.030154` | `-4.9154e+06` | `-5.2475e+06` | `-4.5807e+06` | `-6.5392` | `-0.0023441` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_102` | `4.4908e-06` | `3.8185e-06` | `0.022943` | `-4.5105e+06` | `-4.7583e+06` | `-4.3185e+06` | `-4.2252` | `-0.0018287` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_103` | `4.2518e-06` | `3.6146e-06` | `0.023374` | `-4.5239e+06` | `-4.7638e+06` | `-4.3284e+06` | `-3.7229` | `-0.0018535` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_104` | `4.0045e-06` | `3.4049e-06` | `0.02388` | `-4.5518e+06` | `-4.8148e+06` | `-4.3362e+06` | `-3.5651` | `-0.0018152` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_105` | `3.8264e-06` | `3.4178e-06` | `0.024461` | `-4.591e+06` | `-4.849e+06` | `-4.3689e+06` | `-3.5778` | `-0.0021913` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_106` | `3.5895e-06` | `2.8388e-06` | `0.025119` | `-4.6163e+06` | `-4.8636e+06` | `-4.4024e+06` | `-2.7126` | `-0.00041809` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_107` | `3.1583e-06` | `1.9743e-06` | `0.026609` | `-4.645e+06` | `-4.8352e+06` | `-4.4483e+06` | `-4.019` | `0.0011983` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_108` | `3.0154e-06` | `1.7941e-06` | `0.027431` | `-4.6659e+06` | `-4.8983e+06` | `-4.4766e+06` | `-2.9655` | `0.00072374` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_109` | `1.4871e-05` | `8.3588e-06` | `0.045855` | `-4.9149e+06` | `-5.5317e+06` | `-3.9812e+06` | `-13.437` | `-0.0048038` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_11` | `1.3711e-06` | `9.1426e-07` | `0.028654` | `-4.2144e+06` | `-4.3653e+06` | `-4.1495e+06` | `-2.0496` | `-0.00062779` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_110` | `7.2445e-07` | `6.0371e-07` | `0.032818` | `-4.1306e+06` | `-4.2237e+06` | `-4.1025e+06` | `-11.475` | `-0.00082216` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_111` | `2.6633e-06` | `1.5621e-06` | `0.022273` | `-4.5556e+06` | `-4.7077e+06` | `-4.3093e+06` | `-7.1635` | `-0.00090416` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_112` | `6.0479e-06` | `4.9201e-06` | `0.022618` | `-4.4355e+06` | `-4.703e+06` | `-4.2303e+06` | `-4.3069` | `-0.0013486` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_113` | `3.3193e-06` | `2.8201e-06` | `0.022464` | `-4.232e+06` | `-4.3883e+06` | `-4.0582e+06` | `-5.2214` | `0.00041783` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_114` | `4.2959e-06` | `2.901e-06` | `0.022504` | `-4.2987e+06` | `-4.5052e+06` | `-4.1421e+06` | `-4.5822` | `0.00036951` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_115` | `8.7738e-06` | `5.9442e-06` | `0.022055` | `-4.461e+06` | `-4.7372e+06` | `-4.2494e+06` | `-6.005` | `-0.0047324` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_116` | `2.3344e-06` | `1.5096e-06` | `0.031196` | `-4.9252e+06` | `-5.2599e+06` | `-4.6186e+06` | `-6.9439` | `-0.0033536` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_117` | `2.2212e-06` | `1.4312e-06` | `0.032218` | `-4.9726e+06` | `-5.35e+06` | `-4.613e+06` | `-7.6265` | `-0.0031788` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_118` | `2.4527e-06` | `1.585e-06` | `0.030209` | `-4.8626e+06` | `-5.1936e+06` | `-4.584e+06` | `-5.9557` | `-0.0022394` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_119` | `2.1322e-06` | `1.2102e-06` | `0.033277` | `-5.0516e+06` | `-5.3973e+06` | `-4.648e+06` | `-7.7789` | `-0.0030791` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_12` | `4.5997e-07` | `5.3663e-07` | `0.0286` | `-4.115e+06` | `-4.1592e+06` | `-4.0651e+06` | `0.035056` | `0.00089505` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_120` | `9.7643e-07` | `1.0824e-06` | `0.036323` | `-5.0706e+06` | `-5.7627e+06` | `-4.7117e+06` | `-3.3511` | `-0.0039177` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_121` | `1.1279e-06` | `8.5983e-07` | `0.037139` | `-5.0927e+06` | `-5.4891e+06` | `-4.6719e+06` | `-6.2859` | `-0.0011413` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_122` | `1.0459e-06` | `7.0003e-07` | `0.038322` | `-5.2978e+06` | `-5.5676e+06` | `-4.8285e+06` | `-7.6277` | `-0.002594` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_123` | `3.7991e-07` | `4.4322e-07` | `0.039175` | `-5.1396e+06` | `-5.4579e+06` | `-4.8201e+06` | `-6.2435` | `-0.0011093` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_124` | `1.8749e-06` | `1.1553e-06` | `0.035472` | `-5.0585e+06` | `-5.4944e+06` | `-4.6772e+06` | `-8.0998` | `-0.0019128` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_125` | `2.0263e-06` | `1.2066e-06` | `0.034369` | `-5.0029e+06` | `-5.323e+06` | `-4.6649e+06` | `-7.9035` | `-0.0014221` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_126` | `4.0976e-07` | `3.4147e-07` | `0.037967` | `-4.0355e+06` | `-4.1926e+06` | `-3.9789e+06` | `-10.419` | `-0.00041913` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_127` | `3.2285e-07` | `3.7666e-07` | `0.037915` | `-4.085e+06` | `-4.1131e+06` | `-4.0327e+06` | `-4.4764` | `0.00060881` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_128` | `3.8843e-07` | `4.5317e-07` | `0.038236` | `-4.3247e+06` | `-4.3771e+06` | `-4.1431e+06` | `-1.2751` | `-0.0013511` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_129` | `3.2772e-07` | `2.7309e-07` | `0.041538` | `-3.6786e+06` | `-3.7314e+06` | `-3.6019e+06` | `-12.598` | `-2.4367e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_13` | `4.3237e-06` | `2.9554e-06` | `0.034554` | `-4.157e+06` | `-4.3563e+06` | `-4.069e+06` | `-2.1463` | `-0.00073934` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_130` | `4.4807e-07` | `3.7339e-07` | `0.023381` | `-4.1632e+06` | `-4.2875e+06` | `-4.106e+06` | `-5.9742` | `-0.00058763` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_131` | `7.3402e-07` | `6.1168e-07` | `0.030692` | `-4.0324e+06` | `-4.1751e+06` | `-3.981e+06` | `-8.335` | `-0.00083638` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_132` | `6.3959e-07` | `7.4619e-07` | `0.030646` | `-4.0506e+06` | `-4.0795e+06` | `-4.0178e+06` | `0.42911` | `0.0017743` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_133` | `5.7122e-07` | `4.7602e-07` | `0.027637` | `-4.0592e+06` | `-4.0763e+06` | `-4.0232e+06` | `5.5045` | `0.00056948` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_134` | `9.2763e-07` | `7.7302e-07` | `0.027836` | `-4.2255e+06` | `-4.2689e+06` | `-4.1068e+06` | `-11.249` | `-0.0017213` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_135` | `8.9275e-07` | `1.0415e-06` | `0.027499` | `-4.0746e+06` | `-4.1488e+06` | `-4.0372e+06` | `-12.209` | `-0.00012605` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_136` | `1.4228e-06` | `1.3114e-06` | `0.020696` | `-4.2693e+06` | `-4.3889e+06` | `-4.1523e+06` | `-3.298` | `-0.0017851` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_137` | `4.7577e-07` | `5.5506e-07` | `0.02167` | `-4.0809e+06` | `-4.1149e+06` | `-4.039e+06` | `-10.458` | `9.3467e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_138` | `3.4407e-06` | `2.4127e-06` | `0.022416` | `-4.1832e+06` | `-4.3087e+06` | `-4.0502e+06` | `-3.8778` | `-0.0039195` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_139` | `3.0602e-06` | `2.0226e-06` | `0.022401` | `-4.3371e+06` | `-4.4916e+06` | `-4.182e+06` | `-5.1795` | `1.8806e-07` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_14` | `6.6812e-07` | `5.5677e-07` | `0.033641` | `-3.9809e+06` | `-4.0577e+06` | `-3.9525e+06` | `-3.6822` | `0.00037869` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_140` | `4.315e-06` | `2.7218e-06` | `0.022064` | `-4.5909e+06` | `-4.7935e+06` | `-4.3286e+06` | `-5.6283` | `-0.001321` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_141` | `6.7157e-07` | `5.5965e-07` | `0.022808` | `-4.5255e+06` | `-4.5814e+06` | `-4.3516e+06` | `-1.0685` | `-0.00049143` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_142` | `6.8284e-07` | `7.9664e-07` | `0.02223` | `-4.4358e+06` | `-4.5396e+06` | `-4.3368e+06` | `-4.6016` | `-0.00017646` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_143` | `7.1592e-06` | `4.9095e-06` | `0.02243` | `-4.4354e+06` | `-4.6843e+06` | `-4.1936e+06` | `-3.1968` | `-0.0014213` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_144` | `4.4875e-06` | `3.8241e-06` | `0.022956` | `-4.4998e+06` | `-4.775e+06` | `-4.3546e+06` | `-3.1133` | `-0.00098958` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_145` | `4.2274e-06` | `3.3935e-06` | `0.023389` | `-4.5568e+06` | `-4.8021e+06` | `-4.3626e+06` | `-3.1126` | `-0.0016656` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_146` | `4.0074e-06` | `3.7482e-06` | `0.023899` | `-4.5693e+06` | `-4.8428e+06` | `-4.3613e+06` | `-3.6051` | `-0.0020539` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_147` | `5.5317e-07` | `6.4537e-07` | `0.032651` | `-4.0495e+06` | `-4.1099e+06` | `-3.9564e+06` | `-13.36` | `0.00029047` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_148` | `8.4935e-07` | `6.5986e-07` | `0.033079` | `-4.1669e+06` | `-4.4639e+06` | `-4.0705e+06` | `-3.0576` | `-0.00026736` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_149` | `2.6705e-06` | `1.3868e-06` | `0.0331` | `-4.149e+06` | `-4.2878e+06` | `-4.085e+06` | `2.8282` | `0.00060145` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_15` | `5.7288e-07` | `4.774e-07` | `0.040433` | `-4.2836e+06` | `-4.4725e+06` | `-4.1999e+06` | `5.4581` | `-0.00017565` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_150` | `1.9261e-06` | `1.2503e-06` | `0.034141` | `-4.0214e+06` | `-4.3144e+06` | `-3.9236e+06` | `-11.756` | `-0.0014892` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_151` | `2.5029e-06` | `1.8704e-06` | `0.022215` | `-4.3436e+06` | `-4.5278e+06` | `-4.2384e+06` | `-3.3118` | `-0.00063366` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_152` | `7.5004e-06` | `5.1674e-06` | `0.022468` | `-4.2859e+06` | `-4.4878e+06` | `-4.0554e+06` | `-4.9229` | `-0.0013087` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_153` | `1.1487e-06` | `9.5726e-07` | `0.022635` | `-4.4056e+06` | `-4.4652e+06` | `-4.2224e+06` | `-11.087` | `-0.00080106` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_154` | `2.2648e-06` | `1.6675e-06` | `0.021948` | `-4.4237e+06` | `-4.606e+06` | `-4.2858e+06` | `-4.4524` | `-0.00054379` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_155` | `3.2637e-06` | `2.7781e-06` | `0.022458` | `-4.2686e+06` | `-4.4313e+06` | `-4.0818e+06` | `-5.4174` | `0.00036445` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_156` | `3.0453e-06` | `2.078e-06` | `0.021992` | `-4.509e+06` | `-4.6523e+06` | `-4.3021e+06` | `-8.1728` | `-0.0010981` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_157` | `3.3792e-06` | `2.6274e-06` | `0.022579` | `-4.4989e+06` | `-4.738e+06` | `-4.3424e+06` | `-3.1201` | `-0.00044334` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_158` | `6.414e-07` | `5.345e-07` | `0.02255` | `-4.4018e+06` | `-4.5493e+06` | `-4.3524e+06` | `-2.4822` | `5.0058e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_159` | `3.7888e-06` | `3.0424e-06` | `0.024481` | `-4.5901e+06` | `-4.8418e+06` | `-4.3778e+06` | `-3.1898` | `-0.0015453` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_16` | `4.4675e-07` | `3.723e-07` | `0.040221` | `-4.1728e+06` | `-4.2147e+06` | `-4.1467e+06` | `4.6253` | `1.0326e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_160` | `3.5569e-06` | `2.9769e-06` | `0.025137` | `-4.62e+06` | `-4.8622e+06` | `-4.4107e+06` | `-3.0459` | `-0.00026178` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_161` | `3.3778e-06` | `2.1507e-06` | `0.025862` | `-4.6246e+06` | `-4.8221e+06` | `-4.4377e+06` | `-3.0396` | `0.0008596` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_162` | `3.1562e-06` | `2.0011e-06` | `0.026634` | `-4.6557e+06` | `-4.8822e+06` | `-4.4506e+06` | `-3.201` | `0.00063775` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_163` | `2.6578e-06` | `1.9595e-06` | `0.029253` | `-4.7409e+06` | `-5.0892e+06` | `-4.5131e+06` | `-3.5016` | `0.00095228` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_164` | `2.8973e-06` | `1.8903e-06` | `0.02834` | `-4.7216e+06` | `-4.9596e+06` | `-4.5203e+06` | `-3.1166` | `0.0017053` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_165` | `3.0236e-06` | `1.7839e-06` | `0.027458` | `-4.6937e+06` | `-4.9135e+06` | `-4.4748e+06` | `-3.0789` | `0.0010004` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_166` | `1.4107e-05` | `7.5476e-06` | `0.046228` | `-4.9213e+06` | `-5.6064e+06` | `-3.9517e+06` | `-13.229` | `-0.0040767` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_167` | `6.2537e-07` | `5.2115e-07` | `0.034725` | `-4.2029e+06` | `-4.2564e+06` | `-4.0651e+06` | `-7.439` | `-0.0012183` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_168` | `0.09369` | `0.031059` | `-0.0029945` | `-3.8961e+06` | `-4.5602e+06` | `-3.515e+06` | `-8.3714` | `1.7127` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_168:007` | `0.036982` | `0.012201` | `-0.0048307` | `-3.8928e+06` | `-4.0745e+06` | `-3.5571e+06` | `-7.8246` | `-0.28156` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_169` | `0.024736` | `0.0084946` | `0.012909` | `-3.4657e+06` | `-3.4863e+06` | `-3.4462e+06` | `0.23031` | `0.097254` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_17` | `3.0957e-06` | `1.5563e-06` | `0.038026` | `-3.8721e+06` | `-4.0897e+06` | `-3.7551e+06` | `-11.428` | `0.00071539` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_18` | `1.2469e-05` | `6.855e-06` | `0.047294` | `-4.7703e+06` | `-5.516e+06` | `-3.6044e+06` | `-14.835` | `-0.00097909` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_19` | `1.6364e-06` | `8.8783e-07` | `0.040202` | `-5.2322e+06` | `-5.5676e+06` | `-4.7338e+06` | `-8.9142` | `-0.0029177` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_2` | `5.1298e-07` | `4.2748e-07` | `0.025059` | `-4.6578e+06` | `-4.7071e+06` | `-4.5033e+06` | `-2.4833` | `-0.00060031` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_20` | `7.5821e-07` | `6.3183e-07` | `0.041844` | `-3.9618e+06` | `-4.0489e+06` | `-3.9327e+06` | `-1.8236` | `7.2669e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_21` | `4.0865e-07` | `4.7676e-07` | `0.041997` | `-4.1485e+06` | `-4.2357e+06` | `-4.0578e+06` | `0.59335` | `-0.00064183` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_22` | `4.3988e-07` | `3.6657e-07` | `0.041535` | `-3.9569e+06` | `-4.0128e+06` | `-3.9395e+06` | `-4.3938` | `0.00029185` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_23` | `1.031e-06` | `8.7953e-07` | `0.04077` | `-3.7852e+06` | `-3.8701e+06` | `-3.7246e+06` | `-10.348` | `0.00074146` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_24` | `6.0896e-07` | `5.0747e-07` | `0.041121` | `-4.0255e+06` | `-4.0982e+06` | `-3.9392e+06` | `-7.5163` | `-0.00064444` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_25` | `3.0382e-07` | `2.5318e-07` | `0.040967` | `-3.9717e+06` | `-4.0004e+06` | `-3.9109e+06` | `-8.4622` | `-0.0001678` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_26` | `1.0746e-06` | `7.4386e-07` | `0.041439` | `-4.0725e+06` | `-4.1761e+06` | `-3.8833e+06` | `-9.7454` | `-0.00076182` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_27` | `2.6178e-06` | `2.0828e-06` | `0.039906` | `-4.17e+06` | `-4.3852e+06` | `-3.9778e+06` | `-4.7676` | `-0.0015004` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_28` | `1.689e-06` | `1.4436e-06` | `0.039069` | `-4.1899e+06` | `-4.2927e+06` | `-4.0767e+06` | `-7.1664` | `-0.00077701` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_29` | `1.6639e-06` | `1.3372e-06` | `0.038536` | `-4.0128e+06` | `-4.1389e+06` | `-3.9001e+06` | `-8.2784` | `0.00036769` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_3` | `2.4955e-06` | `1.0693e-06` | `0.025105` | `-4.6637e+06` | `-4.8379e+06` | `-4.4756e+06` | `-3.0497` | `0.0015555` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_30` | `7.1623e-07` | `8.356e-07` | `0.036733` | `-4.1379e+06` | `-4.1751e+06` | `-4.12e+06` | `1.5507` | `0.00018109` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_31` | `1.0292e-06` | `8.5765e-07` | `0.03704` | `-4.3658e+06` | `-4.4216e+06` | `-4.1837e+06` | `2.367` | `-0.0011227` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_32` | `1.3903e-06` | `1.622e-06` | `0.03761` | `-3.8001e+06` | `-3.9301e+06` | `-3.6758e+06` | `-9.5047` | `-4.717e-06` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_33` | `7.5528e-07` | `6.2941e-07` | `0.035697` | `-4.0924e+06` | `-4.1293e+06` | `-4.0047e+06` | `-12.853` | `0.00051416` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_34` | `8.3924e-07` | `6.9937e-07` | `0.035933` | `-4.267e+06` | `-4.3065e+06` | `-4.1356e+06` | `-7.964` | `-0.0012449` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_35` | `7.0922e-07` | `8.2743e-07` | `0.035678` | `-4.0812e+06` | `-4.1071e+06` | `-4.0564e+06` | `-1.3797` | `0.00079289` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_36` | `2.4874e-06` | `1.3138e-06` | `0.036471` | `-4.2434e+06` | `-4.3768e+06` | `-4.1028e+06` | `0.020125` | `-0.0016638` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_37` | `8.7836e-07` | `1.0248e-06` | `0.035148` | `-4.2532e+06` | `-4.3623e+06` | `-4.1485e+06` | `-2.0006` | `-0.0019504` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_38` | `6.4537e-07` | `5.3781e-07` | `0.034928` | `-4.1177e+06` | `-4.1573e+06` | `-4.1046e+06` | `-4.5798` | `0.00034749` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_39` | `1.942e-06` | `9.5896e-07` | `0.033499` | `-4.1328e+06` | `-4.2679e+06` | `-4.0231e+06` | `-6.9393` | `-0.00036953` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_4` | `5.1473e-07` | `4.2894e-07` | `0.025267` | `-4.4647e+06` | `-4.5777e+06` | `-4.4241e+06` | `0.18346` | `8.3453e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_40` | `8.1402e-07` | `9.4969e-07` | `0.030925` | `-4.2118e+06` | `-4.3096e+06` | `-4.1097e+06` | `-3.3298` | `7.8155e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_41` | `4.3934e-07` | `3.6613e-07` | `0.03113` | `-4.2539e+06` | `-4.2871e+06` | `-4.2351e+06` | `-3.311` | `-0.00039081` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_42` | `2.8896e-06` | `2.4202e-06` | `0.031394` | `-4.1882e+06` | `-4.317e+06` | `-4.0848e+06` | `-0.34821` | `-0.00013059` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_43` | `2.2773e-06` | `1.2573e-06` | `0.03273` | `-4.196e+06` | `-4.2873e+06` | `-4.0865e+06` | `-3.4703` | `0.00024432` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_44` | `1.7897e-06` | `8.4405e-07` | `0.031999` | `-4.1592e+06` | `-4.2255e+06` | `-4.0864e+06` | `0.26385` | `0.00035121` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_45` | `9.8243e-07` | `8.187e-07` | `0.030268` | `-4.1394e+06` | `-4.1926e+06` | `-4.1219e+06` | `1.193` | `-0.00069225` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_46` | `5.9466e-07` | `4.9555e-07` | `0.030024` | `-4.0825e+06` | `-4.1082e+06` | `-4.0719e+06` | `-1.0061` | `0.00052898` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_47` | `4.6308e-06` | `1.9752e-06` | `0.029587` | `-4.238e+06` | `-4.3707e+06` | `-4.129e+06` | `-0.81896` | `-0.0010438` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_48` | `2.2801e-06` | `1.4219e-06` | `0.032175` | `-4.8576e+06` | `-5.129e+06` | `-4.6142e+06` | `-3.8324` | `-0.00035011` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_49` | `2.4267e-06` | `1.5264e-06` | `0.031154` | `-4.8423e+06` | `-5.1079e+06` | `-4.5848e+06` | `-3.7858` | `-0.00026829` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_5` | `2.8727e-06` | `1.5938e-06` | `0.025853` | `-4.6091e+06` | `-4.8557e+06` | `-4.4478e+06` | `-2.2935` | `-0.00014588` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_50` | `7.3072e-06` | `4.7698e-06` | `0.034613` | `-4.9315e+06` | `-5.2553e+06` | `-4.5784e+06` | `-5.2618` | `-0.0031293` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_51` | `9.9163e-07` | `7.3614e-07` | `0.038795` | `-5.126e+06` | `-5.3765e+06` | `-4.7158e+06` | `-6.446` | `-0.0023476` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_52` | `1.0536e-06` | `8.0261e-07` | `0.03765` | `-5.143e+06` | `-5.4846e+06` | `-4.7578e+06` | `-5.764` | `-0.0020455` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_53` | `1.9891e-06` | `1.6631e-06` | `0.022714` | `-4.2457e+06` | `-4.391e+06` | `-4.1263e+06` | `0.81225` | `-0.0017852` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_54` | `1.7165e-06` | `1.499e-06` | `0.023273` | `-4.2009e+06` | `-4.3334e+06` | `-4.138e+06` | `0.44334` | `-5.4978e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_55` | `3.9636e-07` | `3.303e-07` | `0.023839` | `-4.2542e+06` | `-4.2944e+06` | `-4.1537e+06` | `-9.7901` | `-0.00014202` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_56` | `7.9631e-06` | `4.4272e-06` | `0.025057` | `-4.2294e+06` | `-4.3687e+06` | `-4.0982e+06` | `-1.3172` | `-0.00085831` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_57` | `3.0096e-06` | `1.9152e-06` | `0.027423` | `-4.6921e+06` | `-4.9198e+06` | `-4.4963e+06` | `-3.0764` | `0.00035417` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_58` | `4.1802e-07` | `3.4835e-07` | `0.028067` | `-4.7451e+06` | `-4.8428e+06` | `-4.6607e+06` | `-4.4818` | `-0.00060362` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_59` | `2.4294e-06` | `1.4587e-06` | `0.028333` | `-4.706e+06` | `-4.9884e+06` | `-4.5324e+06` | `-2.6978` | `-0.0016083` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_6` | `2.5558e-06` | `1.799e-06` | `0.030163` | `-4.8117e+06` | `-5.0777e+06` | `-4.5871e+06` | `-3.5439` | `0.00067505` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_60` | `2.6966e-06` | `1.46e-06` | `0.029208` | `-4.7807e+06` | `-5.0243e+06` | `-4.5562e+06` | `-2.9043` | `0.00033297` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_61` | `3.1494e-06` | `2.2252e-06` | `0.026602` | `-4.6631e+06` | `-4.8869e+06` | `-4.4743e+06` | `-3.231` | `0.0014004` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_62` | `2.4921e-06` | `1.8684e-06` | `0.022217` | `-4.2936e+06` | `-4.4654e+06` | `-4.1934e+06` | `-3.4667` | `-0.00059243` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_63` | `1.1338e-06` | `9.4481e-07` | `0.02264` | `-4.3725e+06` | `-4.4278e+06` | `-4.1966e+06` | `-10.005` | `-0.00085058` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_64` | `3.4577e-06` | `1.701e-06` | `0.02255` | `-4.2315e+06` | `-4.4676e+06` | `-4.1253e+06` | `-1.649` | `-0.00029489` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_65` | `6.0761e-07` | `7.0887e-07` | `0.023466` | `-4.5221e+06` | `-4.6306e+06` | `-4.404e+06` | `-1.8659` | `-0.00040348` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_66` | `5.8061e-07` | `6.7737e-07` | `0.023919` | `-4.57e+06` | `-4.6843e+06` | `-4.4451e+06` | `-2.128` | `-0.00046022` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_67` | `5.5423e-07` | `6.4661e-07` | `0.024455` | `-4.6332e+06` | `-4.7633e+06` | `-4.4921e+06` | `-2.5401` | `-0.00049379` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_68` | `2.6746e-06` | `1.6303e-06` | `0.024445` | `-4.5864e+06` | `-4.7786e+06` | `-4.3787e+06` | `-2.4157` | `0.00049664` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_69` | `5.5437e-07` | `4.6198e-07` | `0.023952` | `-4.3972e+06` | `-4.5395e+06` | `-4.3473e+06` | `-2.3548` | `4.5095e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_7` | `4.4547e-06` | `3.1812e-06` | `0.027035` | `-4.2164e+06` | `-4.3881e+06` | `-4.0978e+06` | `-5.2549` | `-0.0024365` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_70` | `2.8718e-06` | `2.0959e-06` | `0.023852` | `-4.5953e+06` | `-4.7892e+06` | `-4.3903e+06` | `-3.8564` | `-0.0011945` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_71` | `5.8522e-07` | `4.8768e-07` | `0.023398` | `-4.3865e+06` | `-4.5324e+06` | `-4.3351e+06` | `-2.7756` | `7.0337e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_72` | `3.016e-06` | `2.2e-06` | `0.023342` | `-4.5623e+06` | `-4.749e+06` | `-4.367e+06` | `-3.9427` | `-0.0011305` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_73` | `6.121e-07` | `5.1008e-07` | `0.02292` | `-4.3862e+06` | `-4.5426e+06` | `-4.3317e+06` | `-3.1345` | `3.7252e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_74` | `3.1873e-06` | `2.3285e-06` | `0.022913` | `-4.5422e+06` | `-4.7212e+06` | `-4.3554e+06` | `-4.4182` | `-0.001022` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_75` | `6.4769e-07` | `7.5564e-07` | `0.023092` | `-4.4783e+06` | `-4.5789e+06` | `-4.3688e+06` | `-1.7457` | `-0.0003797` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_76` | `6.3179e-07` | `5.2649e-07` | `0.022523` | `-4.3893e+06` | `-4.5487e+06` | `-4.3338e+06` | `-3.8595` | `-6.0836e-06` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_77` | `1.1291e-05` | `7.7248e-06` | `0.022388` | `-4.2249e+06` | `-4.4009e+06` | `-4.0238e+06` | `-5.7723` | `0.0058389` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_78` | `3.014e-06` | `1.7822e-06` | `0.021992` | `-4.5005e+06` | `-4.6295e+06` | `-4.2872e+06` | `-8.2155` | `-0.00099971` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_79` | `3.0707e-06` | `2.6062e-06` | `0.022401` | `-4.3033e+06` | `-4.4627e+06` | `-4.1161e+06` | `-5.7807` | `4.8357e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_8` | `1.0142e-06` | `6.2713e-07` | `0.027712` | `-4.167e+06` | `-4.2617e+06` | `-4.0775e+06` | `-2.6402` | `1.1319e-05` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_80` | `4.2574e-06` | `2.6204e-06` | `0.02206` | `-4.5142e+06` | `-4.7784e+06` | `-4.3032e+06` | `-5.4587` | `-0.0011714` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_81` | `6.6167e-07` | `5.5139e-07` | `0.022212` | `-4.3686e+06` | `-4.5169e+06` | `-4.3175e+06` | `-3.4413` | `8.9864e-06` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_82` | `3.7142e-06` | `2.7366e-06` | `0.02231` | `-4.4738e+06` | `-4.6353e+06` | `-4.3136e+06` | `-4.898` | `-0.00094477` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_83` | `6.8443e-07` | `7.985e-07` | `0.022806` | `-4.4409e+06` | `-4.5397e+06` | `-4.3357e+06` | `-1.3788` | `-0.00040278` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_84` | `3.3639e-06` | `2.4618e-06` | `0.022568` | `-4.5046e+06` | `-4.6686e+06` | `-4.3327e+06` | `-4.2365` | `-0.0010086` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_85` | `3.3899e-06` | `2.5058e-06` | `0.025833` | `-4.609e+06` | `-4.8795e+06` | `-4.4035e+06` | `-1.9985` | `-0.00013548` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_86` | `2.8478e-06` | `1.6442e-06` | `0.028301` | `-4.7157e+06` | `-4.9243e+06` | `-4.5136e+06` | `-4.3564` | `0.0011636` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_87` | `2.6511e-06` | `1.8958e-06` | `0.029202` | `-4.7325e+06` | `-5.0665e+06` | `-4.5021e+06` | `-2.9632` | `0.00079797` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_88` | `8.728e-07` | `7.2734e-07` | `0.038444` | `-4.1147e+06` | `-4.1513e+06` | `-4.1024e+06` | `-7.4489` | `0.00067608` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_89` | `6.7068e-07` | `7.8246e-07` | `0.037949` | `-4.0847e+06` | `-4.214e+06` | `-4.0334e+06` | `-11.988` | `-0.0010063` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_9` | `7.5577e-07` | `8.8173e-07` | `0.028228` | `-4.2593e+06` | `-4.343e+06` | `-4.1695e+06` | `-1.2451` | `-0.00097723` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_90` | `3.8397e-07` | `3.3763e-07` | `0.027783` | `-4.3064e+06` | `-4.4201e+06` | `-4.2597e+06` | `-5.9679` | `-0.001881` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_91` | `4.9271e-07` | `3.4503e-07` | `0.027859` | `-4.2747e+06` | `-4.3713e+06` | `-4.1009e+06` | `-14.295` | `-0.00053578` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_92` | `4.3951e-07` | `5.3938e-07` | `0.028114` | `-4.3762e+06` | `-4.5077e+06` | `-4.2262e+06` | `-10.744` | `-0.0048233` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_93` | `4.0279e-07` | `3.3566e-07` | `0.023231` | `-4.1617e+06` | `-4.1807e+06` | `-4.0979e+06` | `-7.733` | `-0.00015201` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_94` | `6.1941e-06` | `3.8556e-06` | `0.021709` | `-4.2636e+06` | `-4.4355e+06` | `-4.1484e+06` | `-2.2791` | `-0.0034366` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_95` | `1.3233e-06` | `1.3041e-06` | `0.023557` | `-4.3084e+06` | `-4.4247e+06` | `-4.1459e+06` | `-5.2456` | `-0.0023499` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_96` | `2.0111e-06` | `1.1388e-06` | `0.034292` | `-5.0368e+06` | `-5.3618e+06` | `-4.6378e+06` | `-7.7833` | `-0.0025123` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_97` | `5.6967e-06` | `3.2521e-06` | `0.036624` | `-5.0351e+06` | `-5.5251e+06` | `-4.6446e+06` | `-7.4089` | `-0.0059198` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_98` | `2.1276e-06` | `1.4159e-06` | `0.03321` | `-4.968e+06` | `-5.3715e+06` | `-4.6218e+06` | `-7.0541` | `-0.0025106` |
| `propWall` | `rotating_fluid-solid:1-stationary_fluid-solid_99` | `2.2129e-06` | `1.3651e-06` | `0.03216` | `-4.9142e+06` | `-5.2292e+06` | `-4.6052e+06` | `-6.4321` | `-0.0025679` |

## Interpretation

The outlet-minus-inlet area-weighted static-pressure difference is `-4.6527e+06 Pa`, compared with inlet dynamic pressure `83883 Pa`.

The case/data reads cleanly and the basic setup state says the rotating zone is in MRF with the requested omega about the +X axis, absolute velocity formulation, and default operating pressure. That does not make the solution physical: `eta0 > 1` remains rejected. The audit narrows the next target to whether the inlet/outlet convention, pressure jump sign, and wall-force sign are consistent with the intended open-water propeller orientation, then to a longer monitored continuation only after that convention package is confirmed.

## Industry-Standard Sanity Check

For propeller open-water CFD, this is the right gate before DOE: CAD/mesh validity first, then boundary/frame/force convention verification, then convergence and grid sensitivity. Optimizing before this check risks ranking designs by a setup artifact.

## Next Step

Run a low-cost convention control from the same case/mesh: swap axial inlet/outlet direction or omega sign in a short monitored branch, but do not accept any coefficient until load monitors flatten. If the pressure jump reverses or collapses, the issue is convention/setup. If it persists, continue the accepted direction to convergence and then address mesh density/y+.
