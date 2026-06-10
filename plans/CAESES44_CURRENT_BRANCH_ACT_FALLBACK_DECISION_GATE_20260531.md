# CAESES44 Current Branch ACT Fallback Decision Gate - 2026-05-31

Status: `CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_READY_HOLD_INSTALLED_ACT_FIRST`

## Decision

Use the installed CAESES-to-ANSYS ACT extension first because it has already proven no-solve mechanics on copied projects. A custom ACT/App Builder bridge is an engineering fallback only after accepted post-gearcase geometry proves the installed extension cannot preserve P1-P13, geometry regeneration, gearcase_wall identity, or source/model provenance.

## Current Geometry Proof

- Current source evidence fresh: `False`
- Shape evidence pass: `False`
- Smooth nose radius profile: `False`
- Intended profile envelope match: `False`
- Gearcase separated for load accounting: `False`
- Geometry ready for ACT: `False`

## Custom ACT Trigger Criteria

- The accepted current .fdb has fresh geometry/domain proof, including smoothNoseRadiusProfile, radiusProfileMatchesIntendedEnvelope, and separated gearcase_wall accounting.
- The installed CAESES ACT extension is refreshed on a copied Workbench project from that accepted current source.
- A no-solve P1-P13 readback after refresh is missing, stale, or inconsistent with the CAESES manifest.
- A no-solve DP replay after refresh fails to regenerate non-empty SAT/STEP geometry.
- The refreshed Workbench geometry loses or merges gearcase_wall so Fluent cannot separate installed loads from prop-only KT/KQ/eta.
- The failure is recorded in local artifacts without launching Meshing, Fluent, DesignXplorer, optiSLang, or RSO.

## Minimum Custom ACT Scope

- Expose only the accepted P1-P13 CAESES parameters needed for the installed outboard branch.
- Drive CAESES 4.4 as geometry master through FSC/CAESES_crt exports rather than editing the source .fdb from Workbench.
- Export SAT/STEP with stable prop wall and gearcase_wall identity for downstream ANSYS geometry/meshing.
- Run only on copied Workbench projects until readback and no-solve DP replay are proven.
- Remain offline-compatible for the left CFD PC; use existing ANSYS/ACT installs or locally transferred bundles.

## Gate Rows

| Row | Name | Status | Required Before Custom ACT |
|---|---|---|---|
| `decision` | `installed_caeses_act_extension` | `preferred_path` | `refresh_again_after_current_gearcase_geometry_passes` |
| `geometry_gate` | `current_gearcase_geometry_proof` | `blocked_until_geometry_domain_gate_pass` | `true` |
| `failure_evidence` | `postgearcase_p1_p13_readback_failure` | `not_observed` | `required_if_parameters_missing_or_stale_after_refresh` |
| `failure_evidence` | `postgearcase_geometry_regeneration_failure` | `not_observed` | `required_if_sat_step_missing_empty_or_stale` |
| `failure_evidence` | `gearcase_wall_identity_loss` | `not_observed` | `required_if_named_wall_is_missing_or_merged` |
| `failure_evidence` | `source_or_model_fidelity_loss` | `not_observed` | `required_if_installed_extension_cannot_preserve_provenance` |
| `custom_act_scope` | `minimum_custom_act_bridge` | `hold` | `only_after_confirmed_installed_extension_failure` |
| `environment` | `left_cfd_pc_offline_policy` | `required` | `offline_bundle_or_existing_install_only` |
| `solver_gate` | `mesh_fluent_doe_rso` | `blocked` | `not_applicable` |

## Industry-Standard Sanity Check

Keep CAESES 4.4 as geometry master and keep ANSYS/Workbench as the parameter refresh, meshing, solver, and optimization environment. A custom ACT bridge should not replace working native CAESES geometry controls; it should only preserve the same controls and wall identities when the installed extension cannot.
