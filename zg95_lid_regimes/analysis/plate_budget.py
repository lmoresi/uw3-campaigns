"""plate_budget.py (2026-11-25): how much of the plates' convergence the fault takes. Louis, 25 Nov: "My main concern is why
the fault did nothing much in the most recent set."

For checkpoints of runs with or without a fault: the trench from temperature (the slab's coldest node at 150 km depth), the
surface velocity along the surface (cm/yr, tangential, positive toward +theta) averaged over 300-1500 km each side of it,
the convergence (the two plates' speeds toward the trench, added), the fault's slip rate (the step record's "slip", cm/yr)
and its share of the convergence, the slab tip depth (deepest T < 1175 C within 800 km of the trench) and the trench's
drift since the first checkpoint (km, along the surface).

    python3 plate_budget.py <run dir>:<step,step,...> [...]     (container python)"""
import json
import sys

import h5py
import numpy as np

RO, KM = 2.2222222222222223, 2900.0


def load(rd, name, s):
    with h5py.File(f"{rd}/annulus.mesh.{name}.{s:05d}.h5", "r") as h:
        return h["fields/coordinates"][:, :2], h[f"fields/{name}"][:]


for arg in sys.argv[1:]:
    rd, steps = arg.rsplit(":", 1)
    recs = {r["step"]: r for r in json.load(open(f"{rd}/records.json"))}
    th_first = None
    print(f"== {rd.split('/runs/')[-1]}")
    print("   step   Myr | trench drift km | u left / right of trench cm/yr | convergence | fault slip (share) | tip km")
    for s in (int(x) for x in steps.split(",")):
        st = json.load(open(f"{rd}/state_{s:05d}.json"))
        unit = st.get("model_unit", {"myr": 266496.8, "cm_yr": 1.0e-6 / 2.9e6 * 3.15576e7 * 100})
        xT, T = load(rd, "T", s)
        T = T.reshape(-1)
        th = np.arctan2(xT[:, 1], xT[:, 0])
        d = (RO - np.hypot(xT[:, 0], xT[:, 1])) * KM
        th_ref = float(st.get("theta_trench", 0.0)) if th_first is None else th_first
        near = np.abs(np.angle(np.exp(1j * (th - th_ref)))) * RO * KM < 2500
        m = near & (np.abs(d - 150) < 10)
        th_tr = th[m][np.argmin(T[m])]
        if th_first is None:
            th_first = th_tr
        a = np.angle(np.exp(1j * (th - th_tr))) * RO * KM       # signed surface km from the trench
        tip = d[(np.abs(a) < 800) & (T * 2500 < 1175) & (d > 150)].max()
        xV, V = load(rd, "V", s)
        V = V.reshape(len(xV), -1)
        thv = np.arctan2(xV[:, 1], xV[:, 0])
        dv = (RO - np.hypot(xV[:, 0], xV[:, 1])) * KM
        av = np.angle(np.exp(1j * (thv - th_tr))) * RO * KM
        ut = (-V[:, 0] * np.sin(thv) + V[:, 1] * np.cos(thv)) * unit["cm_yr"]
        top = dv < 5
        left = top & (av < -300) & (av > -1500)
        right = top & (av > 300) & (av < 1500)
        uL, uR = float(np.mean(ut[left])), float(np.mean(ut[right]))
        conv = uL - uR       # the left plate moving toward +theta and the right toward -theta both close the gap
        rec = recs.get(s, {})
        slip = rec.get("slip_max")
        slip_cm = float(slip) * unit["cm_yr"] if slip is not None and np.isfinite(slip) and st.get("faults") else None
        share = f"{slip_cm:5.2f} ({slip_cm / conv:4.0%})" if slip_cm is not None and conv > 0.05 else "   -"
        drift = np.angle(np.exp(1j * (th_tr - th_first))) * RO * KM
        print(f"   {s:4d} {st['t'] * unit['myr']:5.1f} | {drift:7.0f} | {uL:6.2f} / {uR:6.2f} | {conv:6.2f} | {share} | {tip:5.0f}")
