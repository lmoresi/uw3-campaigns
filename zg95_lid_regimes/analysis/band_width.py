"""band_width.py (2026-12-11): the damage band's width across the fault against the rollback rate. Louis, 10 Dec (via the
hub): "For the particle-based damage, does the rollback rate depend on how wide the damage zone becomes ?"

For each run, the checkpoints nearest every <every> Myr: at fault depths 30, 60 and 100 km, the base damage field
(plastic_strain, the field the rheology reads) sampled along the fault's normal, +-150 km; the band's FWHM (the contiguous
run above half the profile's peak that contains the peak), its peak, and how far the peak sits from the fault (+ toward
the overriding plate). The trench is the fault's top (state theta_trench), its drift in km along the surface since the
first checkpoint (- = rollback, as slab_dip_time/plate_budget), and the rollback rate over the window ending at that
checkpoint (cm/yr, + = rolling back).

    python3 band_width.py <runs dir> <run,run,...> [every Myr, default 10]     (container python)"""
import glob
import json
import sys

import h5py
import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

RO, KM, MYR = 2.2222222222222223, 2900.0, 266496.81851598347
DEPTHS = (30.0, 60.0, 100.0)
OFF = np.linspace(-150.0, 150.0, 301)        # km along the normal, 1 km apart

root, runs = sys.argv[1], sys.argv[2].split(",")
every = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0


def fwhm(prof):
    i = int(np.nanargmax(prof))
    pk = prof[i]
    if not np.isfinite(pk) or pk <= 0:
        return np.nan, np.nan, np.nan
    half = pk / 2
    lo = i
    while lo > 0 and prof[lo - 1] >= half:
        lo -= 1
    hi = i
    while hi < len(prof) - 1 and prof[hi + 1] >= half:
        hi += 1
    # linear crossings
    left = OFF[lo] if lo == 0 else OFF[lo - 1] + (half - prof[lo - 1]) / (prof[lo] - prof[lo - 1]) * (OFF[lo] - OFF[lo - 1])
    right = (OFF[hi] if hi == len(prof) - 1 else
             OFF[hi] + (prof[hi] - half) / (prof[hi] - prof[hi + 1]) * (OFF[hi + 1] - OFF[hi]))
    return right - left, pk, OFF[i]


for run in runs:
    states = sorted(glob.glob(f"{root}/{run}/state_*.json"))
    have = {int(f[-8:-3]) for f in glob.glob(f"{root}/{run}/annulus.mesh.plastic_strain.*.h5")}
    times = []
    for f in states:
        s = int(f[-10:-5])
        if s in have:
            st = json.load(open(f))
            times.append((st["t"] * MYR, s, st["theta_trench"]))
    times.sort()
    pick, nxt = [], 0.0
    for t, s, th in times:
        if t >= nxt:
            pick.append((t, s, th))
            nxt = (np.floor(t / every) + 1) * every
    th0 = pick[0][2]
    # which sign of theta is rollback: the overriding plate's side; take it from the fault's points (the fault dips
    # under the overriding plate, so its deep end lies on the overriding side of its top)
    print(f"== {run}")
    print("   Myr  step | drift km  rate cm/yr |  FWHM km at 30 / 60 / 100 km  | peak at 30/60/100 | peak offset km")
    prev = None
    for t, s, th in pick:
        st = json.load(open(f"{root}/{run}/state_{s:05d}.json"))
        P = np.asarray(st["faults"][0]["points"], float)
        r = np.hypot(P[:, 0], P[:, 1])
        P = P[r <= RO]
        dense = np.vstack([a + np.outer(np.linspace(0, 1, 40, endpoint=False), b - a) for a, b in zip(P[:-1], P[1:])]
                          + [P[-1:]])
        dep = (RO - np.hypot(dense[:, 0], dense[:, 1])) * KM
        top_th = np.arctan2(dense[np.argmin(dep), 1], dense[np.argmin(dep), 0])
        deep_th = np.arctan2(dense[np.argmax(dep), 1], dense[np.argmax(dep), 0])
        over_sign = np.sign(np.angle(np.exp(1j * (deep_th - top_th))))     # +1: overriding plate toward +theta
        drift = np.angle(np.exp(1j * (th - th0))) * RO * KM * over_sign    # + toward the overriding plate = advance
        # rollback = the trench moving toward the incoming plate: drift < 0
        rate = np.nan
        if prev is not None and t > prev[0]:
            rate = -(drift - prev[1]) * 1e5 / ((t - prev[0]) * 1e6)       # km/Myr -> cm/yr, + = rolling back
        prev = (t, drift)
        with h5py.File(f"{root}/{run}/annulus.mesh.plastic_strain.{s:05d}.h5", "r") as h:
            xy, g = h["fields/coordinates"][:, :2], h["fields/plastic_strain"][:].ravel()
        tree = cKDTree(xy)
        ws, pks, offs = [], [], []
        for zd in DEPTHS:
            k = np.where(np.diff(np.sign(dep - zd)) != 0)[0]
            if not len(k):
                ws.append(np.nan); pks.append(np.nan); offs.append(np.nan)
                continue
            k = k[0]
            c = dense[k] + (zd - dep[k]) / (dep[k + 1] - dep[k]) * (dense[k + 1] - dense[k])
            tng = dense[min(k + 20, len(dense) - 1)] - dense[max(k - 20, 0)]
            tng /= np.linalg.norm(tng)
            nrm = np.array([-tng[1], tng[0]])
            # + toward the overriding plate: the side the surface point above the fault's deep end lies on
            far = dense[np.argmax(dep)] / np.linalg.norm(dense[np.argmax(dep)]) * RO
            if np.dot(far - c, nrm) < 0:
                nrm = -nrm
            line = c + np.outer(OFF / KM, nrm)
            near = tree.query_ball_point(c, 200.0 / KM)
            ip = LinearNDInterpolator(xy[near], g[near])
            prof = ip(line)
            w, pk, off = fwhm(prof)
            ws.append(w); pks.append(pk); offs.append(off)
        f3 = lambda a, fmt: " / ".join(fmt.format(v) if np.isfinite(v) else "  -" for v in a)
        print(f"{t:6.1f} {s:5d} | {drift:7.0f} {rate:7.2f}    | {f3(ws, '{:4.0f}')} | {f3(pks, '{:4.2f}')} | "
              f"{f3(offs, '{:+4.0f}')}")
