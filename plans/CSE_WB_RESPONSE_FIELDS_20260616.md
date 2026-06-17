# CSE WORK ORDER — Auto-expose Workbench output parameters (response fields)

**Date:** 2026-06-16
**Branch:** `cse-wb-output-params`
**Status:** DONE + DEPLOYED 2026-06-16. GUI-verified (owner): readsession of CW_8.cse in the project's CFD-Post registered the objective+constraint aliases as Workbench output parameters in the Parameter Set (~23 shown = our 21 + ~2 pre-existing project params; no duplicates flagged). Merged to `main`, pushed to CFD PC (push_20260616_212520_299, 4 files SHA-256 verified). Doc-backed by ANSYS_LOCAL_RESOURCE_INDEX.md "Workbench Output Parameters (Response Fields)".

## Mission
Owner manually marks each CFD-Post expression as a Workbench output parameter in every
new optimization project (tedious, error-prone). Have `CW_8.cse` / `TW_7.cse` emit the
exposure automatically so DesignXplorer / optiSLang / Workbench read the objective +
constraints back without per-expression clicking. Owner confirmed (2026-06-16) they set
these by hand each time, so there is no pre-existing auto-registration to clash with.

## Mechanism (discovered from the saved state)
Source of truth: `C:\ansys_projects\IE_CW_VTF_files\dp196\TFF\Post\Turbomachinery Fluid Flow.cst`.
A CFD-Post expression is exposed to Workbench via a top-level `PARAMETERIZATION:` block:

```
PARAMETERIZATION:
  RESPONSE FIELD:<expression name>
    Expression Name = <expression name>
    Method = Expression
  END
END
```

(The `.cst` had exactly one — `A00`, the one the owner had clicked. `Workbench ID = N` on
the DATA READER object is just the CFD-Post cell's system id, NOT a per-expression marker.)

## Scope (owner decision 2026-06-16: option 1 = bake into CSE; objective + constraints only)
Selection rule = alias **role token** ∈ {OBJ, CON, GATE}. INFO trackers and the
A90/A91/B90/B91 DoNotOptimize diagnostics are intentionally excluded.
- CW_8.cse: **A00–A20** (21 response fields).
- TW_7.cse: **B00–B17, B21–B26** (24 response fields; B18–B20 are INFO, excluded).

## Changes
- `CW_8.cse`: `PARAMETERIZATION` block (21 RESPONSE FIELDs) after the alias LIBRARY (post-L728).
- `TW_7.cse`: `PARAMETERIZATION` block (24 RESPONSE FIELDs) after the alias LIBRARY (post-L930).
- `tools\check-cse.ps1`: taught `Get-CclOpenToken` that `RESPONSE FIELD:<name>` is a block
  opener (else its `END` skews block-balance → false "stray END"). `PARAMETERIZATION:`
  already matched the bare-token pattern.
- `validate-cse-project.ps1`: mirrored the same `RESPONSE FIELD` open-token recognition
  in `Test-CseAliasHandoff` (kept in lockstep with check-cse).

### Stale-pattern guard note
`check-cse`'s `Test-StalePatterns` bans the literal strings `OUTPUT PARAMETER` / `Params_`
(remnants of the abandoned self-rolled DOE-CSV export). The guard was **kept intact**; the
new comments use the accurate CFD-Post term "response fields" so they describe the feature
without re-introducing the banned export terminology. Do not reword back to "output
parameter" without narrowing the guard under owner sign-off.

## Verification
- `validate-cse-project.ps1 -RequirePerl`: PASS (block balance, alias audit, cross-file
  contract schema 1.5, all alias + check-cse detector fixtures).
- `validate-cse-project.ps1 -BaselineRun` (CFD PC, run 20260616_203858): **PASS** — CW exit 0
  / 76 metrics, TW exit 0 / 70 metrics, schema 1.5. CFD-Post parses the PARAMETERIZATION
  blocks with no crash; report + AI-handoff JSON unaffected. **Proves crash-safety only.**

## CLOSED — owner-gated steps (all done 2026-06-16)
1. **Workbench GUI verification — DONE.** Owner ran `>readsession C:/ansys_projects/_wb_param_review/CW_8.cse`
   in the project's CFD-Post Command Editor; the objective+constraint aliases registered as
   Workbench output parameters in the Parameter Set. (computer-use cannot drive the CFD-PC GUI —
   RDP synthetic input does not forward — so the owner ran it; agent guided.)
2. **Merged + deployed — DONE.** Merged to `main` (`5fcf6c5`), pushed via `push-cse`
   (push_20260616_212520_299, 4 files SHA-256 verified), drift baseline committed. Staged
   `C:\ansys_projects\_wb_param_review` review folder removed.

## OPEN follow-up
- **Confirm the ~23 vs 21 output-param count.** Our CW block defines exactly 21 (A00–A20); the
  owner saw "roughly 23" in the Parameter Set. Almost certainly ~2 pre-existing project params
  (e.g. the hand-marked A00 plus one other), NOT duplicates of our 21 — but not yet eyeballed.
  Next time in that project's Parameter Set, confirm there is exactly one entry per A00–A20 and
  identify the extra ~2. If any are stray duplicates of our aliases, delete the manual ones
  (the CSE block is now the single source). Low priority; does not affect report/JSON output.
- **Validator cross-check — DONE** (branch `cse-wb-rf-parity-validator`). `Test-CseAliasHandoff`
  now asserts, for any file that ships a RESPONSE FIELD block: every OBJ/CON/GATE alias is exposed,
  no INFO/DoNotOptimize alias is, and each `RESPONSE FIELD`'s `Expression Name` matches both the
  field name and a defined alias. Negative fixture `alias_audit_bad_response_field_parity.fixture`
  pins all three sub-checks; full validator green; drift-tested against a CW_8 copy. (The production
  files already exercise the `Get-CclOpenToken` open-token change, so a revert is also caught.)

