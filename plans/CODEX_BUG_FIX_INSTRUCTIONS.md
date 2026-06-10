# Bug Fix Instructions for `Ansys_CSE`

You are tasked with fixing a few identified edge-case bugs in the automated CFD system located at `C:\AI_projects\Ansys_CSE`. Please apply the following fixes:

## 1. Fix the 0-aligned sector bug in `periodic_sector_pairs`
**File:** `tools/run-openprop-pyfluent-mrf-smoke.py`
**Location:** Inside the `periodic_sector_pairs` function (around line 206)

**Issue:** The logic forces periodic boundaries to be on strictly opposite sides of the XZ plane:
```python
if centroid_a[1] * centroid_b[1] >= 0.0:
    continue
```
If a sector spans from 0 to 120 degrees, one of the boundary centroids will have y = 0. The product will be exactly `0.0`, triggering the `>= 0.0` condition and erroneously skipping the valid periodic pair.

**Recategorization:** Verification on 2026-05-29 found `57/57` CAESES MRF summaries used `domainTopology: full`, and `0/57` used `sector_periodic`. This bug blocks future 120-degree sector DOE cost reduction, but it is not a candidate cause of the current full-360 baseline anomaly. Evidence: `plans/CAESES44_MRF_DOMAIN_TOPOLOGY_AUDIT_20260529.csv/.json/.md`.

**Fix:** Change the condition to use a geometry-scaled positive tolerance so a boundary centroid exactly on the XZ plane is allowed, while same-side sector faces are still rejected. Example intent:
```python
yz_scale = max(abs(centroid_a[1]), abs(centroid_a[2]), abs(centroid_b[1]), abs(centroid_b[2]), 1e-9)
if centroid_a[1] * centroid_b[1] > (yz_scale * 1e-8) ** 2:
    continue
```

## 2. Fix the Weight Masking Bug in `scalar_stats`
**File:** `tools/run-openprop-pyfluent-mrf-smoke.py`
**Location:** Inside the `scalar_stats` function (around line 976)

**Issue:** When filtering NaNs from the values array, the weights array is only masked if its length is strictly greater than or equal to the original unmasked `mask` length:
```python
w = w[: len(mask)][mask] if len(w) >= len(mask) else w
if len(w) == len(arr) and np.isfinite(w).any() and float(np.sum(w)) != 0.0:
    row["areaWeightedMean"] = float(np.average(arr, weights=w))
```
If `weights` happens to be shorter than `mask` but its length accidentally matches the new *masked* `arr` length, the `else w` branch leaves `w` unmasked. The code then pairs up the `w` elements with the `arr` elements incorrectly.

**Fix:** Ensure that `weights` is validated against the original unmasked length before applying the mask. If weights are shorter than the original values array, fall back to unweighted stats; do not assume a coincidental post-mask length match means the weights were pre-masked. Example intent:
```python
if len(w) >= len(mask):
    w = w[:len(mask)][mask]
else:
    # Mismatched length, safely fall back to unweighted
    w = None
```

## 3. Clean up the `__pycache__` artifacts
**File/Location:** Workspace root (`C:\AI_projects\Ansys_CSE`)

**Issue:** Running `.\tools\test-ansys-cse-workspace-health.ps1` fails the `pycache_check` because there is a `__pycache__` directory left in the workspace.

**Fix:** Run `.\tools\maintain-codex-workfolders.ps1 -Apply` or simply delete the `__pycache__` directories from the workspace so the health gate passes cleanly.
