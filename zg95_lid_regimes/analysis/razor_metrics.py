"""razor_metrics.py (2026-12-11): the three numbers for the sensitivity table, per run: the shallow phase (the span of
model time with the slab's dip at 200 km under 70 deg: onset, end, duration, least dip and when), the peak rollback (the
fault top's least drift, km, and when) and the mean convergence to 100 Myr (cm/yr, the plates' speeds toward the trench
from the base-mesh V at checkpoints every ~10 Myr, as plate_budget.py).

    python3 razor_metrics.py <runs dir> <run,run,...>     (container python)"""
import glob
import json
import subprocess
import sys

import numpy as np

MYR = 266496.81851598347
HERE = __file__.rsplit("/", 1)[0]
root, runs = sys.argv[1], sys.argv[2].split(",")
print("run          | shallow phase (dip200 < 70): onset-end Myr (dur), least dip @ Myr | peak rollback km @ Myr | "
      "convergence to 100 Myr cm/yr")
for run in runs:
    out = subprocess.run([sys.executable, f"{HERE}/slab_dip_time.py", f"{root}/{run}/records.json", str(MYR), "1"],
                         capture_output=True, text=True).stdout.splitlines()
    rows = []
    for ln in out[1:]:
        p = ln.replace("*", " ").split()
        try:
            rows.append([float(v) for v in p[:6]])
        except (ValueError, IndexError):
            pass
    a = np.array(rows)
    t, d200, top = a[:, 1], a[:, 3], a[:, 5]
    # the initial slab (46 deg) steepens first; the shallow phase is the first contiguous span back under 70 deg after
    # the dip has once reached 70
    steep = np.nonzero(d200 >= 70)[0]
    win = (t > 30) & (t < 150)
    i = np.argmin(np.where(win, d200, 99))
    phase = f"none; least {d200[i]:3.0f} deg @ {t[i]:4.0f}"
    # (the dip is noisy step to step: a contiguous span splits; take the first and last time under 70 deg in 30-150 Myr
    # after the first steepening, and the total time under 70 between them)
    if len(steep):
        k0 = steep[0]
        m = (np.arange(len(t)) > k0) & win & (d200 < 70)
        if m.any():
            k = np.nonzero(m)[0]
            dt = np.diff(t, append=t[-1])
            under = np.sum(dt[k[0]:k[-1] + 1][d200[k[0]:k[-1] + 1] < 70])
            phase = (f"{t[k[0]]:5.0f}-{t[k[-1]]:4.0f} ({under:3.0f} under), {d200[i]:3.0f} deg @ {t[i]:4.0f}")
    j = np.argmin(top)
    # convergence: checkpoints nearest 10, 20, ..., 100 Myr
    st = {int(f[-10:-5]): json.load(open(f))["t"] * MYR for f in glob.glob(f"{root}/{run}/state_*.json")}
    have = {int(f[-8:-3]) for f in glob.glob(f"{root}/{run}/annulus.mesh.V.*.h5")}
    steps = sorted(s for s in st if s in have)
    pick = sorted({min(steps, key=lambda s: abs(st[s] - T)) for T in range(10, 101, 10)})
    pb = subprocess.run([sys.executable, f"{HERE}/plate_budget.py", f"{root}/{run}:" + ",".join(map(str, pick))],
                        capture_output=True, text=True).stdout.splitlines()
    conv = []
    for ln in pb:
        p = ln.split("|")
        if len(p) > 3:
            try:
                conv.append(float(p[3].split()[0]))
            except (ValueError, IndexError):
                pass
    print(f"{run:12s} | {phase:46s} | {top[j]:6.0f} @ {t[j]:4.0f} | {np.mean(conv) if conv else float('nan'):4.2f} "
          f"({len(conv)} pts)")
