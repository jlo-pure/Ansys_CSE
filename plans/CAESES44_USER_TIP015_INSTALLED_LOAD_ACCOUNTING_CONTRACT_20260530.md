# CAESES44 User TIP0.15 Installed Load Accounting Contract - 2026-05-30

Status: `INSTALLED_LOAD_ACCOUNTING_CONTRACT_IMPLEMENTED_WAITING_FOR_GEARCASE_MESH`

## Decision

The PyFluent MRF runner now has an explicit installed-propeller load-accounting path for a future CAESES-exported stationary gearcase/nose-cone wall.

The propeller coefficients and shaft torque remain scoped to rotating propeller surfaces only. A named `gearcase_wall` is tracked as a stationary installed-system load and is excluded from `KT`, `KQ`, `eta0`, and shaft torque integration.

## Tool Changes

- `tools\run-openprop-pyfluent-mrf-smoke.py`
  - adds `--gearcase-wall-name-tokens`, defaulting to `gearcase_wall,gearcase,nosecone,nose_cone`;
  - detects named gearcase/nose-cone wall zones after boundary selection;
  - records `boundaryZoneMap.gearcaseWalls`;
  - records `selectionEvidence.gearcaseWallSelection`;
  - removes matched gearcase walls from prop coefficient and shaft-torque wall sets;
  - adds `reports.installedWallGroupReports`;
  - adds `reports.installedLoadAccounting`.
- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1`
  - exposes `-GearcaseWallNameTokens`;
  - passes the token list to the remote PyFluent runner.
- `tools\test-openprop-regression.py`
  - adds `installed_gearcase_wall_selector`;
  - checks that `gearcase_wall` is excluded from prop coefficients and shaft torque.

## Reporting Contract

| Report group | Surfaces | Use |
|---|---|---|
| `prop_coefficient` | `propWalls` | `KT`, `KQ`, `eta0`, and prop-only thrust/torque. |
| `gearcase` | `gearcaseWalls` | Stationary gearcase drag/thrust contribution only. |
| `full_system` | `propWalls + gearcaseWalls` | Installed axial force comparison; not a propeller shaft metric. |

## Industry-Standard Sanity Check

ITTC open-water guidance defines propeller thrust, torque, `KT`, `KQ`, `J`, and `eta0` from the propeller measurements, while separately documenting fairings and measuring appendage/duct/pod forces where applicable. It also calls for a smooth upstream nose cap with a gap-free hub connection for conventional propeller test installations.

ANSYS Fluent MRF guidance treats the domain as stationary and rotating subdomains coupled across an interface, with the moving-zone interaction represented as a frozen-rotor approximation. That supports keeping the gearcase wall stationary and outside the rotating shaft-torque report unless a deliberate stationary-wall-in-rotor experiment is explicitly labeled.

Sources:

- ITTC 7.5-02-03-02.1, Open Water Test, Revision 04, 2021: https://ittc.info/media/11808/75-02-03-021.pdf
- Ansys Fluent 2025 R2 Theory Guide, Multiple Reference Frame Model: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_th/flu_th_sec_mrf.html

## Current Gate State

The source CAESES file still has no proven dedicated `|02_solid|gearcase_final` export, so this is implemented solver-side readiness, not a completed CFD branch.

Next required gate:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_after_manual_save_001 `
  -RunProbe `
  -PassThru
```

Only run the installed-gearcase MRF smoke after the object-path probe, shape gate, domain gate, wall-zone recovery, and mesh gate pass.
