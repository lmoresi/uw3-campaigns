"""upper_plate_damage.py (2026-12-11): is the damage on the overriding plate's side of the fault continuous from the
surface to the slab? Louis, 11 Dec: "the mesh-based damage models have a continuous band in the upper plate that runs
to the surface whereas the particle damage is not continuous. It seems there is a gap between the near surface and the
slab at some depth".

For each run:step, at fault depths 2.5, 5, 10, ... 150 km: the base damage field (plastic_strain) and log10 viscosity
sampled along the fault's normal on the overriding side, at 5, 10, 20 and 40 km from the fault, and the most damage
within 0-40 km on that side; the same on the subducting side at 10 km for reference. Also the fault's split depth (where
the slip plane starts), from the state.

    python3 upper_plate_damage.py <runs dir> <run:step,run:step,...>     (container python)"""
import json
import sys

import h5py
import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

RO, KM, MYR = 2.2222222222222223, 2900.0, 266496.81851598347
DEPTHS = [2.5, 5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 120, 150]
OFFS = [5.0, 10.0, 20.0, 40.0]
root = sys.argv[1]


def field(path, name):
    with h5py.File(path, "r") as h:
        return h["fields/coordinates"][:, :2], h[f"fields/{name}"][:].ravel()


for item in sys.argv[2].split(","):
    run, s = item.split(":")
    s = int(s)
    st = json.load(open(f"{root}/{run}/state_{s:05d}.json"))
    f0 = st["faults"][0]
    P = np.asarray(f0["points"], float)
    P = P[np.hypot(P[:, 0], P[:, 1]) <= RO]
    dense = np.vstack([a + np.outer(np.linspace(0, 1, 40, endpoint=False), b - a) for a, b in zip(P[:-1], P[1:])]
                      + [P[-1:]])
    dep = (RO - np.hypot(dense[:, 0], dense[:, 1])) * KM
    xy, g = field(f"{root}/{run}/annulus.mesh.plastic_strain.{s:05d}.h5", "plastic_strain")
    xe, le = field(f"{root}/{run}/annulus.mesh.log10_eta.{s:05d}.h5", "log10_eta")
    xp, ep = field(f"{root}/{run}/annulus.mesh.edot_plastic.{s:05d}.h5", "edot_plastic")
    sec = st["model_unit"]["myr"] * 1.0e6 * 3.15576e7
    tp = cKDTree(xp)
    tg, te = cKDTree(xy), cKDTree(xe)
    far = dense[np.argmax(dep)] / np.linalg.norm(dense[np.argmax(dep)]) * RO
    keys = [k for k in f0 if "split" in k or "attach" in k or "bridge" in k]
    print(f"== {run} step {s}, {st['t'] * MYR:.1f} Myr; " + ", ".join(
        f"{k}={f0[k]:.4g}" if isinstance(f0[k], (int, float)) else f"{k}={f0[k]}" for k in keys))
    print(" fault depth km | damage on the overriding side at 5/10/20/40 km | max 0-40 | log10 eta at 10/20 km |"
          " damage subducting side 10 km | plastic strain rate /s over 5/10 km, under 5 km")
    for zd in DEPTHS:
        k = np.where(np.diff(np.sign(dep - zd)) != 0)[0]
        if not len(k):
            continue
        k = k[0]
        c = dense[k] + (zd - dep[k]) / (dep[k + 1] - dep[k]) * (dense[k + 1] - dense[k])
        tng = dense[min(k + 20, len(dense) - 1)] - dense[max(k - 20, 0)]
        tng /= np.linalg.norm(tng)
        nrm = np.array([-tng[1], tng[0]])
        if np.dot(far - c, nrm) < 0:
            nrm = -nrm
        near = tg.query_ball_point(c, 80.0 / KM)
        ip = LinearNDInterpolator(xy[near], g[near])
        neare = te.query_ball_point(c, 80.0 / KM)
        ipe = LinearNDInterpolator(xe[neare], le[neare])
        line = np.linspace(0, 40, 41)
        prof = ip(c + np.outer(line / KM, nrm))
        # points above the surface come back nan (outside the mesh): shown as "-"
        at = [ip(c + o / KM * nrm)[0] for o in OFFS]
        ea = [ipe(c + o / KM * nrm)[0] for o in (10.0, 20.0)]
        sub = ip(c - 10.0 / KM * nrm)[0]
        nearp = tp.query_ball_point(c, 80.0 / KM)
        ipp = LinearNDInterpolator(xp[nearp], ep[nearp])
        epo = [ipp(c + o / KM * nrm)[0] / sec for o in (5.0, 10.0)]
        eps = ipp(c - 5.0 / KM * nrm)[0] / sec
        f = lambda v, fm: (fm.format(v) if np.isfinite(v) else "   -")
        print(f"   {zd:6.1f}      | " + " ".join(f(v, "{:6.2f}") for v in at) +
              f" | {f(np.nanmax(prof) if np.isfinite(prof).any() else np.nan, '{:6.2f}')} | " +
              " ".join(f(v, "{:5.2f}") for v in ea) + f" | {f(sub, '{:6.2f}')} | " + " ".join(f(v, "{:8.1e}") for v in epo) + " " + f(eps, "{:8.1e}"))
