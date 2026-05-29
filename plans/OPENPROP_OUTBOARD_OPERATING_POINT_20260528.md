# OpenProp / CAESES 15x23 Outboard Operating Point

Date: 2026-05-28

## Purpose

Set the propeller CFD screening point from the user's outboard calculator inputs instead of the original OpenProp coefficient-validation point.

## User Inputs

- propeller pitch: `23 in`
- gear ratio: `2.5:1`
- engine speed: `3800 rpm`
- actual boat speed: `29 mph`
- displayed propeller slip: `12%`
- target propeller diameter: `15 in`

## Derived CFD Inputs

- propeller speed: `3800 / 2.5 = 1520 rpm`
- shaft rate: `1520 / 60 = 25.3333333333333 rev/s`
- angular speed: `2*pi*25.3333333333333 = 159.174027781883 rad/s`
- advance speed: `29 mph * 0.44704 = 12.96416 m/s`
- advance ratio: `12.96416 / (25.3333333333333 * 0.381) = 1.34315789473684`

The exact displayed slip inputs are rounded. With `23 in`, `1520 rpm`, and exactly `29 mph`, the computed slip is `12.4027459954233%`; with exactly `12%` slip, speed would be about `29.133 mph`. The CFD point uses the actual speed value, so `VA=12.96416 m/s` and `J=1.34315789473684`.

## Repo Change

The named operating points are in:

`config\openprop-operating-points.json`

Default CFD screening point:

`outboard_15x23_29mph_1520rpm`

Validation-only point:

`openprop_j125_validation`

The main Fluent launchers now resolve the default point through `tools\cfd-common.ps1` and pass `operatingPointName` through to Python summaries:

- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1`
- `tools\invoke-openprop-pyfluent-transient-probe.ps1`
- `tools\invoke-openprop-sliding-mesh-feasibility.ps1`
- `tools\invoke-openprop-internal-passage-probe.ps1`

Use `-OperatingPoint openprop_j125_validation` only when intentionally comparing to the original OpenProp `J=1.25`, `VA=1.0 m/s`, `125.984 rpm` coefficient baseline.

## Validation Performed

- loaded both named operating points from PowerShell
- parsed edited PowerShell scripts with `[scriptblock]::Create(...)`
- compiled edited Python runners with `python -m py_compile`
- ran `git diff --check` on the touched paths
