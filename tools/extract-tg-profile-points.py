"""Print blade LE/TE profile points (cm -> mm, r/theta/z) from a TurboGrid state (.tst) or the state embedded in a .wbdp."""
import math
import re
import sys

text = open(sys.argv[1], encoding="utf-8-sig", errors="replace").read().replace("\\n", "")
blade = line = pt = None
pts = {}
for l in text.splitlines():
    m = re.match(r"^ {4}BLADE:(.+)$", l)
    if m:
        blade = m.group(1).strip()
        continue
    m = re.match(r"^ {6}GEO LINE:(.+)$", l)
    if m:
        line = m.group(1).strip()
        continue
    m = re.match(r"^ {8}PROFILE POINT:(.+)$", l)
    if m:
        pt = m.group(1).strip()
        continue
    m = re.match(r"^ {10}Requested Position = (.+)$", l)
    if m and blade and line:
        v = [float(re.findall(r"[-+0-9.eE]+", x)[0]) for x in m.group(1).split(",")]
        pts.setdefault((blade, line), []).append((pt, v))
for (b, ln), lst in pts.items():
    print(b, "|", ln)
    for name, (x, y, z) in lst:
        print(f"   {name:8s} r={math.hypot(x, y) * 10:.3f} mm theta={math.degrees(math.atan2(y, x)):.2f} deg z={z * 10:.3f} mm")
