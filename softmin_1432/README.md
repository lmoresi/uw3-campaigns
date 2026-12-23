# #1432: does an exact yield law fail from a warm start on harder cases?

`harder_cases.py` runs a visco-elastic yielding Stokes model step by step, with the
stress history committed once per step after the last solve, and reports Newton and
Krylov iterations, failed steps and retries per step (`STEP` lines) and totals (`RES`).

```
python harder_cases.py <fixture> <law> <start> [dt]        # dt default 0.05
mpirun -np N python harder_cases.py band3d min warm         # parallel is fine; output on rank 0
```

- **law:** `softmin` (the default law, δ 0.1), `min` (exact), `cap` (exact below yield,
  rounded above, δ 0.01; the law proposed in the issue).
- **start:** `warm` (the previous step's fields), `cold` (`zero_init_guess=True` every
  step), `retry` (warm, then once from zero if the warm solve failed).
- **environment:** `CELL` sets the 3-D cell size (default 0.2), `TRAC` the traction as a
  fraction of the band's yield stress (0.3), `ETA` the viscosity (default 1e4; G = 1).

## Fixtures

| fixture | what | load |
|---|---|---|
| `band3d` | 3-D unit box, inclined weak band (τ_y 0.3, host 10) | top wall driven at speed 1 |
| `hsub3d` | 3-D unit box, horizontal band across the whole box | traction 0.25 (0.83 of the band's yield stress) |
| `band`, `wide` | 2-D box 2 x 1, inclined band, half-width 0.08 / 0.25 | wall driven |
| `cycle` | `band`, wall: load 10, stop 4, reverse 4, reload 10 steps | wall driven |
| `hsub`, `hcycle` | 2-D, horizontal band across the box; `hcycle` loads, removes, reverses, reloads | traction |
| `usub` | 2-D, uniform yield stress 0.3 (the box in #1432 at a lower stress) | traction |
| `nofit` | horizontal band under a traction above its strength: no equilibrium exists | traction 0.5 |

## Asked of the larger machine

The 3-D cases at a finer mesh, in parallel: `band3d` and `hsub3d`, each with `min` at
`warm`, `cold` and `retry`, plus `softmin warm`; `CELL=0.1` at np 4-8, then smaller if
there is room. Also `hsub3d` with `TRAC=0.95`. Report the `RES` lines and any step with
`failed 1` (its Newton count and whether the retry rescued it).

## Measured on a macOS laptop (serial)

- `band3d`, cell 0.2: no failure with any law or start. Newton totals over 20 steps:
  `min` warm 53, from zero 81; `cap` warm 54, from zero 82; `softmin` 57.
- `hsub3d`, cell 0.25, `min` warm: 1-2 Newton per step, no failure, the band held at
  the exact 0.25.
- 2-D wall-driven band, wide band and load/unload/reload cycle: no failure from any
  start; zero starts cost about twice the warm ones.

Underworld development team with AI support from Claude Code
