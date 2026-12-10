# Minimal recipe M: sensitivity table (draft, 11 Dec 2026)

**Purpose.** Louis, 10 Dec: "the minimalist recipe and understand what each parameter does", before the 2D slab
modeller and elasticity. Each knob M keeps, changed one at a time, and its effect on three numbers.

**Base run.** M = Q17yhMw:
- 17 km band, gentlest fault top joining from 40 km;
- TI weak plane, eta_w 0.001;
- slip damage sigma 17 km on both walls;
- yield zone 40 km wide, subducting side only, above 40 km;
- particle damage.

**Provisional (11 Dec): every particle row.** The particle-to-mesh transfer in driver b56495c read only 0.45–0.9 of
the particles' own damage: about 0.55 on the subducting side, and 0.45–0.67 in the overriding plate at 10–35 km fault
depth (`analysis/damage_transfer_fill.py`). So the particle runs applied roughly half their damage to the rheology. The
fix is `-uw_damage_fill` (driver b169787). Q17yhw and M are to be rerun with it before these rows are refilled. P rows
below are marked P*.

**Damage method.** P = particle damage, the standard from 10 Dec. **mesh** = mesh damage, which had the wedge
artefact that roughly doubles rollback. Compare a mesh row only with its own mesh baseline, given in the row.

**The three numbers**, all at equal model time (`analysis/razor_metrics.py`, which calls `analysis/slab_dip_time.py` and `analysis/plate_budget.py`):
- **Shallow phase:** the least slab dip at 200 km depth within 30–150 Myr and when it occurs, plus the time spent under
  70 deg.
- **Peak rollback:** the fault top's largest drift toward the incoming plate.
- **Speed:** mean convergence over 10–100 Myr.

**Run spread.** Each case is one run. Reruns of the same case spread by a few %, so differences
under ~5–10 % are not resolved.

| Knob (M's value) | Change | Damage | Shallow phase: least dip @ Myr (time under 70) | Peak rollback km @ Myr | Speed cm/yr | Reading | Particle run needed? |
|---|---|---|---|---|---|---|---|
| **Damage method** (particles) | mesh → particles, on Q17yh | P vs mesh | 57° @ 71 (23) vs 55° @ 74 (76) | −145 @ 153 vs −284 @ 139 | 3.55 vs 3.66 | mesh damage roughly doubled rollback and lengthened the shallow phase (the wedge artefact) | done |
| **M vs Q17yh** | zone on the subducting side only + slip sigma 20 → 17 | P* | M 58° @ 73 (17) vs 57° @ 71 (23) | −137 @ 102 vs −145 @ 153 | 3.41 vs 3.55 | equivalent within the run spread | done |
| **Fault top** (gentlest join from 40 km) | sharp top: join from 20 km at two rungs | P* | 66° @ 73 (6) vs 58° @ 73 (17) | −52 @ 149 vs −137 @ 102 | 3.37 vs 3.41 | needed: the sharp top loses ~60 % of the rollback and most of the shallow phase. Mesh agrees (Q17y −160 vs Q17yh −284) | done |
| Fault top: attach depth alone (40 km) | 20 or 60 km, still the gentlest join | — | — | — | — | not isolated: the sharp-top run changed depth and join together | **yes** |
| **Weak plane** (eta_w 0.001) | no plane (eta_w 1) | mesh | 63° @ 68 (18) vs Q17yh 55° @ 74 (76) | −111 vs −284 | 3.49 vs 3.66 | the plane is needed | **yes** |
| Weak plane | eta_w 0.01 (on C) | mesh | 63° @ 78 (19) vs C 62° @ 80 (20) | −160 vs −176 | 3.48 vs 3.51 | its strength matters little; the plane's presence matters | **yes** (one run) |
| **Slip-damage sigma** (17 km) | 20 → 17 | mesh | 56° @ 78 (46) vs 55° @ 74 (76) | −251 vs −284 (−12 %) | 3.56 vs 3.66 | small | **yes**: 0 km and ~30 km bracket it |
| Slip damage sigma 0 (none) | 20 → 0 (Q17z, sharp top) | mesh | — | no rollback | ~2.8 | slip damage needed for speed | (covered by the bracket) |
| **Slip-damage sides** (both walls) | overriding wall only (Su) | mesh | 64° @ 62 (14) | −95 vs −284 | 3.52 | both walls needed for rollback | low priority (hub) |
| Slip-damage sides | subducting wall only (Sl) | mesh | none; least 80° | −18 | 2.79 | fails: slow, vertical slab | low priority |
| **Yield-zone side** (subducting only) | both sides | P* | 58° @ 71 (18) vs 58° @ 73 (17) | −142 vs −137 | 3.49 vs 3.41 | the overriding plate needs no zone (confirms mesh Zl −281 vs Q17yh −284) | done |
| Yield-zone side | overriding only (Zu) | mesh | none; least 76° | 0 | 2.01 | fails | no |
| **Yield-zone width** (40 km) | 20 km (W on Q17yh; M2 on M) | mesh | W 59° @ 82 (33); M2 61° @ 81 (23) | W −216 (−24 %); M2 −191 vs M −244 (−22 %) | 3.65; 3.52 | width matters with mesh damage | **yes** |
| **Yield-zone depth limit** (40 km) | 20 km (D) | mesh | 60° @ 81 (42) | −203 (−28 %) | 3.62 | matters with mesh damage | **yes** |
| **Transfer kernel** (one rung = 17 km) | 10 km (Q10yhMwk vs Q10yhMw) | P* | running | running | running | sets the band's floor (FWHM 21–31 km in every particle run, `analysis/band_width.py`); the direct width test. If it matters, damage width becomes a stated physical length, not tied to the rung | running (job 5131) |
| Damage source smoothing | 17 km (Mws) | P* | 59° @ 72 (16) | −132 vs −137 | 3.42 | no effect: dropped | done |
| **Healing** (533 Myr, only above 1750 °C) | none tested | — | — | — | — | inert as configured: heal_T 1750 °C, so it acts only in hot mantle, and 533 Myr is longer than the runs | no |
| **Resolution** (17 km band, uniform cells) | 10 km cells in a box round the trench | mesh: Q10yhM vs Q17yhM | 59° @ 81 (59) vs 57° @ 75 (42) | −371 vs −244 | 3.49 vs 3.51 | resolution adds ~50 % rollback with mesh damage | running (Q10yhMw, job 5130) |

**Particle reruns still needed:** six cases, three nodes as pairs.
- attach depth;
- no plane (eta_w 1);
- slip sigma 0 and 30;
- zone width 20;
- zone depth 20;
- optionally eta_w 0.01.

Order proposed to Louis: attach depth, slip sigma 0/30, zone width 20 and zone depth 20 first; no plane (eta_w 1)
last, since mesh damage already showed the plane is required.

**Numerical settings, not in the table:**
- birth threshold 1e-3 (affects only the band's tails);
- removal eps 1e-3;
- particle spacing 0.4 rung (sampling).
