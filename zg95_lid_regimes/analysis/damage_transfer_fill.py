"""damage_transfer_fill.py (2026-12-11): does the particle-to-mesh damage transfer read low where the particle cloud is
thin? damage_to_base (b56495c) sets each base node to sum(w d) / max(sum(w), w_full), w_full = 2 pi sigma^2 / spacing^2
(the weight sum of a full cloud at the birth spacing), so a node whose cloud is thinner than "full" gets less than the
particles' own mean. Louis, 11 Dec, saw a gap in the overriding plate's damage at 10-35 km in the particle runs.

From a checkpoint's damage swarm (positions + damage) and the base field: for base nodes near the fault, binned by the
fault depth and side, the median fill (sum(w) / w_full), the base field, and the particles' own weighted mean
sum(w d) / sum(w).

With a floor fraction f (optional third argument), also the proposed transfer sum(w d) / max(sum(w), f w_full): its
ratio to the particles' own mean, and how it fades across the band's edge (nodes 25-45 km from the fault).

    python3 damage_transfer_fill.py <run dir> <step> [f]     (container python)"""
import json
import sys

import h5py
import numpy as np
from scipy.spatial import cKDTree

RO, KM, MYR = 2.2222222222222223, 2900.0, 266496.81851598347
rd, s = sys.argv[1], int(sys.argv[2])
ff = float(sys.argv[3]) if len(sys.argv) > 3 else None
st = json.load(open(f"{rd}/state_{s:05d}.json"))
S = float(st["rung_spacing"])
p = st["params"]
sp = float(p.get("uw_damage_spacing_km", 0)) / KM if float(p.get("uw_damage_spacing_km", 0)) > 0 else 0.4 * S
rk = float(p.get("uw_damage_kernel_km", 0)) / KM if float(p.get("uw_damage_kernel_km", 0)) > 0 else S
sig = rk / 2
w_full = 2 * np.pi * sig ** 2 / sp ** 2
with h5py.File(f"{rd}/annulus.damage_swarm.{s:05d}.h5") as h:
    px = h["coordinates"][:]
with h5py.File(f"{rd}/annulus.damage_swarm.damage.{s:05d}.h5") as h:
    pd = h["data"][:].ravel()
with h5py.File(f"{rd}/annulus.mesh.plastic_strain.{s:05d}.h5") as h:
    nx, nv = h["fields/coordinates"][:, :2], h["fields/plastic_strain"][:].ravel()

# fault, densified; side of each node: + = overriding (the side the fault's deep end lies toward)
P = np.asarray(st["faults"][0]["points"], float)
P = P[np.hypot(P[:, 0], P[:, 1]) <= RO]
dense = np.vstack([a + np.outer(np.linspace(0, 1, 40, endpoint=False), b - a) for a, b in zip(P[:-1], P[1:])] + [P[-1:]])
dep = (RO - np.hypot(dense[:, 0], dense[:, 1])) * KM
d, k = cKDTree(dense).query(nx)
k = np.clip(k, 1, len(dense) - 2)
tng = dense[k + 1] - dense[k - 1]
nrm = np.c_[-tng[:, 1], tng[:, 0]]
far = dense[np.argmax(dep)] / np.linalg.norm(dense[np.argmax(dep)]) * RO
sgn = np.sign(np.einsum("ij,ij->i", nx - dense[k], nrm)) * np.sign(np.einsum("ij,ij->i", far - dense[k], nrm))
sel = (d * KM < 45) & (d * KM > 2) & (dep[k] < 160)
dist = d[sel] * KM
nodes = nx[sel]
pairs = cKDTree(nodes).sparse_distance_matrix(cKDTree(px), rk, output_type="ndarray")
w = np.exp(-0.5 * pairs["v"] ** 2 / sig ** 2)
wsum = np.bincount(pairs["i"], weights=w, minlength=len(nodes))
wd = np.bincount(pairs["i"], weights=w * pd[pairs["j"]], minlength=len(nodes))
fill = wsum / w_full
own = np.where(wsum > 0, wd / np.maximum(wsum, 1e-30), 0)
new = wd / np.maximum(wsum, (ff if ff else 1.0) * w_full)
base = nv[sel]
zd, side = dep[k][sel], sgn[sel]
print(f"{rd.rstrip('/').split('/')[-1]} step {s} ({st['t'] * MYR:.1f} Myr): {len(px)} particles; spacing {sp * KM:.1f} km, "
      f"kernel {rk * KM:.1f} km, w_full {w_full:.1f}")
print(" fault depth km | side       | nodes | fill sum(w)/w_full | base field | particles' own mean | base / own"
      + (f" | f={ff}: new / own" if ff else ""))
for a, b in ((2, 10), (10, 20), (20, 35), (35, 50), (50, 80), (80, 120), (120, 160)):
    for sd, nm in ((1, "overriding"), (-1, "subducting")):
        m = (zd >= a) & (zd < b) & (side == sd) & (dist < 25)
        if m.sum() < 3:
            continue
        print(f"   {a:3d}-{b:<3d}      | {nm:10s} | {m.sum():5d} | {np.median(fill[m]):6.2f}"
              f"             | {np.median(base[m]):6.2f}     | {np.median(own[m]):6.2f}"
              f"              | {np.median(base[m]) / max(np.median(own[m]), 1e-9):5.2f}"
              + (f"      | {np.median(new[m] / np.maximum(own[m], 1e-9)):5.2f}" if ff else ""))
if ff:
    print(" band edge, by distance from the fault (all depths, both sides): fill / old base / new / own (medians)")
    for a, b in ((2, 10), (10, 20), (20, 30), (30, 40), (40, 45)):
        m = (dist >= a) & (dist < b)
        print(f"   {a:2d}-{b:<2d} km: {np.median(fill[m]):5.2f} / {np.median(base[m]):6.2f} / {np.median(new[m]):6.2f} / "
              f"{np.median(own[m]):6.2f}  ({m.sum()} nodes)")
