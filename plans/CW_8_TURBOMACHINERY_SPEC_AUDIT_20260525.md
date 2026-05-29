# CW_8 Turbomachinery Spec Audit - Modern Compressor Wheel

Date: 2026-05-25

Scope: Review `CW_8.cse` screening limits against modern centrifugal compressor / turbocharger compressor-wheel practice. This is a screening audit, not a final compressor-map validation.

## Findings

| Area | Industry-aligned target | `CW_8.cse` status | Action |
|---|---:|---|---|
| De Haller / relative diffusion | Prefer `W2/W1 >= 0.75`; treat `~0.70-0.72` as the normal preliminary average/meanline lower bound. Radial/centrifugal compressors can tolerate lower local values than axial-cascade rules, so local minimum should not be hard-gated at `0.72` in the compact optimizer handoff. | Was labeled `Ave` and gated at `0.68`; reciprocal diffusion ratio was `<=1.45`. | Updated active CSE gate to `CON DeHaller Meanline GE 0p75` and `CON Rel Diffusion Ratio LE 1p33`; old names retained as aliases. |
| Spanwise De Haller | Use average/meanline as the stable optimizer constraint and keep local minimum as a diagnostic. Suggested compact Vista TF gate: average `>=0.72`; preferred target `>=0.75`; local min warning around `0.60-0.65`; no useful hard max except checking unrealistic acceleration/unloading trends. | `CW_8.cse` only has commonCEL LE/TE scalar velocities, so it is a meanline/row check. `VistaTFCentrifugalCompressorReport.cse` now reports compact `De Haller Ave GE 0p72` and row-level `Local Min De Haller info`. | Kept `CW_8.cse` label as meanline. Use Vista TF row loading for average constraint plus local-min diagnosis. |
| Tip speed / tip Mach | High-pressure turbo wheels can be transonic; stress and map limits matter. Project screening target is `Mtip <= 1.25` hard preliminary limit, with `<= 1.20` preferred for optimizer trim guidance. | CSE now uses `SIM Mtip LE 1p25` and top alias `A06 CW CON Tip Speed Mach LE 1p25`; the choke-risk and tip-speed-trim advisors use `1.20` as the soft target. | Direct `U te` m/s warning can still be added later if material/stress data is available. |
| Inlet relative Mach | Modern high-PR wheels often run near transonic inducer conditions; local shroud peaks are still key choke/shock indicators. | CSE uses `CON M rel le shroud LE 1p10` as a strict screen, plus spread/hub checks. | No code change in this pass. It is conservative; review after we have stable CFD/map points. |
| Flow coefficient | Published centrifugal compressor examples and reviews show wider possible ranges than `0.04-0.12`; high-flow modern wheels may approach `~0.14-0.15` depending on definition. | CSE uses `SIM Inlet Flow Coeff 0p04 to 0p12`. | No code change because definitions vary. Treat as trend until normalized to the same coefficient definition used by references. |
| Work/head coefficients | Literature ranges overlap roughly `0.4-0.7`, but definitions vary by ideal/actual work, slip, and outlet station. | CSE head coeffs are `0.45-0.62` / `0.48-0.65`; work input coeff is `0.60-0.78`. | No code change; high PR target may justify upper loading, but validate against stable CFD and map behavior. |
| Diffuser Cp | Vaneless diffuser `Cp ~0.40-0.60` is a reasonable early screen; `>0.60` should be caution unless using a matched vaned diffuser. | CSE uses `0.40-0.60` and notes `0.60-0.70` with vaned diffuser. | Keep. |
| Efficiency | For this 67 mm high-PR track, `EtaIsen >=0.72` usable seed and `>=0.75` strong is consistent with project target screening. | CSE gates `Effs >=74%`, `Effp >=76%` and rejects impossible `>100%`. | Keep for promoted CFD candidates; meanline-only seeds can use the looser project doc range. |
| Conservation/reliability gates | Mass balance, power balance, rothalpy/energy consistency, and y+ treatment should block DOE training before aero ranking. | CSE already has power, mass-flow, rothalpy, efficiency sanity, and wall-treatment gates. | Keep. |

## References Checked

- Garrett Motion, compressor-map selection guidance: pressure ratio, corrected flow, efficiency islands, speed lines, surge and choke context.
- BorgWarner EFR documentation: compressor map / dimensions / turbine matching context for turbocharger selection.
- Fischer et al., transonic centrifugal compressor design review: modern design uses optimized backsweep, splitter length, meridional contouring, outlet kinetic energy management, and CFD-supported validation.
- IntechOpen centrifugal compressor impeller design study: relative velocity ratio / De Haller target above about `0.75`, with separation risk reduced by higher local diffusion margin.
- Vista TF CSE local project implementation: compact handoff uses average row-loading De Haller `GE 0p72`; local minimum remains row-level diagnostic information.

## Next Recommendation

Run one current stable CW result through the updated `CW_8.cse` and compare `CON DeHaller Meanline GE 0p75` with Vista TF average and local-min De Haller when available. If average passes but local min is below about `0.60-0.65`, flag the candidate for manual diffusion review before promotion.
