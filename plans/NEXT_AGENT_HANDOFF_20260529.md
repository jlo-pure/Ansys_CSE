# Next-Agent Handoff — CAESES → Ansys Marine Propeller (15×23P)

**Date:** 2026-05-29
**Status:** BLOCKED on baseline physics. Mesh + solver numerics are healthy; the geometry/kinematics setup is producing unphysical thrust. Do **not** start DOE/RSO until the baseline reproduces accepted coefficients.

---

## 1. Project in one paragraph

CAESES 4.4 → Ansys Fluent open-water CFD automation for a 15" diameter, 23" pitch, 3-blade propeller (4.5" hub). Pipeline: CAESES parametric geometry → SAT/STEP export → Fluent meshing → steady MRF solve → planned DOE/RSO optimization. Active project dir:
`ansys_projects/caeses44_propeller_15x23p_native_tip_smooth_20260528_001/propeller.fdb`

---

## 2. Current state (working vs. broken)

| Stage | Status | Evidence |
|---|---|---|
| CAESES geometry parametrization | Working | `propeller.fdb` exports valid SAT/STEP for TIP_SMOOTHING ∈ [0.01, 0.15] |
| STEP topology audit (BRep) | Working w/ caveats | `plans/CAESES44_15X23P_TIP_TOPOLOGY_AUDIT_20260527.md` — 27 faces, 61 edges, no fragmentation; 3 near-zero tip edges remain |
| Fluent meshing (TIP_SMOOTHING ≤ 0.15) | Working | `pyfluent_step_runs/...param015_ztox_fixfh_improve_mesh_20260528_001` — 361,299 cells, min OQ 0.0293, clean mesh check. ≥0.25 fails import/front-closure |
| MRF solver setup | **Broken (geometry)** | `pyfluent_mrf_runs/...mrf_it25_20260528_001` — KT=1.686, KQ=0.265; mass balance closes 0.34%. ~10× expected |
| Real-op MRF validation | **Blocked** | `plans/CAESES44_15X23P_OUTBOARD29_FINE_G35V120_MRF_VALIDATION_20260528.md` — fine grid (839k) agrees with baseline grid <1%, but absolute values unphysical |
| DOE / RSO readiness | Not ready | Baseline must be valid first |

**Key insight:** Grid convergence passing proves the *mesh* is correct, not the *geometry*. KT ≈ 1.9–2.4 with η > 1.0 vs. accepted KT ≈ 0.17 / KQ ≈ 0.207 → ~10–12× gap. The error is geometry or kinematics, not numerics.

---

## 3. Prioritized actions

### P1 — Resolve the baseline coefficient anomaly (blocks everything)
Audit the CAESES side: **pitch sign, blade handedness (RH vs LH), rotation sign (omega), and inflow direction** against the 29 mph / 1520 rpm operating point. A 10× KT with η>1 points to inverted pitch or reversed rotation. Independently re-confirm where the "accepted" KT≈0.1695 / KQ≈0.207 reference came from (OpenProp? published data?). Run only short (25–50 iter) MRF smokes until coefficients are plausible.
- Evidence: `plans/CAESES44_15X23P_CORRECTED_AXIS_SOLVER_STABILITY_GATE_20260528.md`: *"The branch still fails physical validity. KT remains about 1.89-2.37, KQ about 0.276-0.348, and open-water efficiency remains greater than 1.0."*
- Docs: `resources/Ansys_Fluent_Users_Guide.pdf` & `Ansys_Fluent_Theory_Guide.pdf` (MRF / rotating reference frame, sign conventions); `resources/Ansys_Fluent_Tutorial_Guide_2023_R1.pdf` (rotating-machinery tutorial to validate setup against a known case).

### P2 — Don't promote TIP_SMOOTHING=0.15 yet
It's the first value that meshes cleanly, but its MRF smoke still sits in the bad high-load family (abs(KT)=1.686). Re-validate only after P1. Keep TIP_SMOOTHING ≤ 0.15.
- Evidence: `plans/CAESES44_15X23P_NATIVE_TIP_SMOOTHING_ANSYS_GATE_20260528.md`: *"The 25-iteration real-op MRF smoke passed setup/mass balance but stayed in the known corrected-axis high-load family."*

### P3 — Root-cause the 3 near-zero tip edges in CAESES (not downstream)
The stock `propellertip` feature collapses each blade tip to a singular point. Fix in the CAESES Feature Definition Editor with a finite rounded/elliptical cap that preserves TIP_PARAMETER — do NOT patch STEP or use aggressive Fluent repair. Prior attempts failed because the downstream `|02_solid|blade|blade` BRep op rejects altered caps; isolate with a simple cap (cone/ellipsoid) before a full lofted ring.
- Evidence: `plans/CAESES44_15X23P_NATIVE_TIP_CONTROL_DEEP_DIVE_20260528.md`.
- Docs: `resources/CAESES Help/Geometry_Modeling/Blade_Modeling.html` (generic blade type for marine propellers; rake/skew/pitch; `CAD > blade > propeller`); `resources/CAESES Help/Geometry_Modeling/BReps_and_Solids.html` — use the **edge-color diagnostic** (Green = closed/clean, Red = open, Magenta = >2 partner edges) and the **Close Non-Planar/Planar Holes** operations to verify the new cap is watertight before export.

### P4 — Git cleanup before more work
17 modified files (compressor `CW_8.cse`/`TW_7.cse` mixed with propeller plans), ~100+ untracked plan files, and a malformed `.gitignore` (line 25 is a bare `*.` with no newline). Separate compressor vs. propeller work, fix `.gitignore`, commit with a clear message, and tag a stable point (e.g. `propeller-baseline-audit-20260529`).

### P5 — Write a single baseline-reference doc
Define OpenProp design point (D, P, hub D, speed, RPM, advance ratio J), expected KT/KQ/η, mesh/y+ requirements, and Fluent setup (turbulence model, MRF vs sliding mesh, BCs). The accepted numbers are currently scattered with no authoritative source.

### P6 — Sequence to DOE (only after P1)
Baseline reproduction (25–50 iter sanity) → convergence (100–200 iter, residual flatness) → grid GCI <5% → single-factor perturbation (±TIP_SMOOTHING) → balanced DOE (central composite, ~5–9 pts) with per-design mesh/MRF checks. Don't skip gates.
- Docs: `resources/DesignXplorer_Users_Guide.pdf`, `resources/DesignXplorer_Optimization_Tutorials_2023_R1.pdf`, `resources/Methods_for_Multi-Disciplinary_Optimization_and_Robustness_Analysis.pdf`; CAESES-native `resources/CAESES Help/Optimization/` (Sampling_Methods, Optimization_Methods, Best_Practices) and `Integrations/optiSLang.html`.

---

## 4. Local reference library (`resources/`)
Full **Ansys 2023 R1** doc set — 246 PDFs (~2.4 GB) — plus **CAESES Help** (HTML). Most relevant:
- **MRF / solver:** `Ansys_Fluent_Users_Guide.pdf`, `Ansys_Fluent_Theory_Guide.pdf`, `Ansys_Fluent_Tutorial_Guide_2023_R1.pdf`, `Ansys_Fluent_Text_Command_List.pdf` (for pyfluent journaling).
- **Meshing:** `ANSYS_Meshing_Users_Guide.pdf`, `ANSYS_Meshing_Tutorial_Guide_2023_R1.pdf`.
- **Geometry (CAESES):** `CAESES Help/Geometry_Modeling/Blade_Modeling.html`, `BReps_and_Solids.html`.
- **Automation pipeline:** `CAESES Help/Automation/Software_Connector/` (Input_Geometry, Computation, Result_Values).
- **DOE/RSO:** DesignXplorer guides + CAESES `Optimization/`.

---

## 5. Red flags
1. Unphysical baseline (KT ~10× high, η>1) blocks all downstream work — geometry/kinematics, not numerics.
2. Large uncommitted changeset mixing compressor + propeller work; malformed `.gitignore`.
3. CAESES `propellertip` replacement stalled (BRep rejects altered cap); TIP_SMOOTHING=0.15 is a workaround, not the topology fix.
4. No authoritative baseline-reference doc for the accepted coefficient band.
