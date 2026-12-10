"""slab_dip_time.py (2026-11-28): the slab's dip against model time at 100, 200 and 300 km depth, from the fitted fault in
each record (the fault lies on the slab top; steps whose fit failed repeat the old fault and are marked *). Dip = the
angle of the fault's chord between depth z-25 and z+25 km, measured from the local horizontal; and the fault top's
position along the surface from the run's first top (km, + toward the incoming plate's side is not assumed: signed in
the direction of increasing theta).
    python3 slab_dip_time.py <records.json> <myr per model time unit> [every]"""
import json
import sys

import numpy as np

RO, KM = 2.2222222222222223, 2900.0
recs = json.load(open(sys.argv[1]))
myr, every = float(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 6
th_first, prev_nb = None, None
print("step   Myr   dip100 dip200 dip300  top shift km")
for x in recs:
    if not x.get("faults"):
        continue
    f = x["faults"][0]
    p = np.asarray(f["points"])
    r = np.hypot(p[:, 0], p[:, 1])
    th = np.unwrap(np.arctan2(p[:, 1], p[:, 0]))
    d = (RO - r) * KM
    s = th * RO * KM                                   # along the surface, km
    th_first = th_first if th_first is not None else float(f["theta"])
    frozen = prev_nb is not None and x.get("n_built") == prev_nb
    prev_nb = x.get("n_built")
    if x["step"] % every and not frozen:
        continue
    o = np.argsort(d)
    dips = []
    for z in (100, 200, 300):
        if d.max() < z + 25:
            dips.append(float("nan"))
            continue
        a, b = np.interp(z - 25, d[o], s[o]), np.interp(z + 25, d[o], s[o])
        dips.append(np.degrees(np.arctan2(50.0, abs(b - a))))
    shift = (float(f["theta"]) - th_first) * RO * KM
    print(f"{x['step']:4d}{'*' if frozen else ' '} {x['t'] * myr:5.1f}  " + "  ".join(f"{v:5.0f}" for v in dips) + f"   {shift:8.0f}")
