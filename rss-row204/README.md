# Resident-set growth in the slab workbench (dev-hub row 204)

Per-step memory from five 12-step test runs of the zg95 slab workbench, all on the
Kaiju cluster (ANU; compute nodes of 52 cores, two sockets), node n3, 26 MPI ranks
per run. Each file lists `step  max-RSS-over-ranks-MB`, read from `/proc/self/statm`
once per step and reduced with an MPI max.

Every run restarts the same model from the same checkpoint (Q17yhMw, step 160, about
70 Myr), so they differ only in how the damage is carried. The faulted (split) solver
mesh is rebuilt every step in all of them.

| file | damage (`-uw_damage_swarm`) | driver commit (local / pushed) | underworld3 overlay | node sharing |
|---|---|---|---|---|
| Q17yhMw0c.txt | 0: mesh field, no damage particles | 68640a8 / 5c90e59 | df079a50 + #1397 + the `project` follow-up | alone |
| Q17yhMw1c.txt | 1: particles, base mesh | ff73c78 / cbf0fe6 | df079a50 + #1397 + the `project` follow-up | with Q17yhMw2r |
| Q17yhMw2r.txt | 2: particles, lumped projection on the solver mesh | ff73c78 / cbf0fe6 | df079a50 + #1397 + the `project` follow-up | with Q17yhMw1c |
| Q17yhMw2p.txt | 2: particles, nodal reconstruction (order 1, rank-local) | b396d24 / dbff092 | df079a50 + f3af3198 + ef86312c | alone |
| Q17yhMw2q.txt | 2: particles, nodal reconstruction (order 0, shadow particles) | 6cf5136 / f09d4d6 | df079a50 + the #1397 series | alone |

The driver is `zg95_lid_regimes/drivers/slab_workbench.py` on `kaiju/slab-workbench`.
In 0c the line is printed after the advection solve; in the others it is printed
after the damage-swarm step, a few hundred milliseconds later in the same step.

## What the runs show

Every run grows the same way: about 650 MB at the first step, about 850 MB at the
second, then about +5 MB a step to 935-950 MB at step 172. The mode-0 run, which has
no damage particles, grows like the others, so the growth is not the damage swarm or
the per-mesh swarm that mode 2 builds. The candidates left are the per-step rebuild
of the faulted mesh (its DMs, solvers and variables) and the checkpoints (every two
steps). At +5 MB a step, a 1000-step production run would grow by about 5 GB per rank.
