# #1438: FMG on a SphericalShell whose finest level is smoothed (measured for the maintainer; nothing posted)

#1438 (closed, unmerged) adds `smooth_refinement` (default True) and `radial_grading` to
`SphericalShell`. Its files were overlaid on development b3f23290 (Python only, on a build of the
same compiled sources). Mesh: SphericalShell(0.5, 1.0, cellSize 1/4, refinement=2), default file
transfer, the same base for all three variants: 93,696 finest cells.

- `stokes1438.py variant bc pc eta`: P2-P1 Stokes. Velocity-block iterations, PC, pc_fallbacks,
  and the default-tolerance solution against a 1e-10 solve.
- `hier1438.py variant`: Poisson with preconditioner="fmg". Then, for every level, the minimum
  signed scaled Jacobian, inverted cells, wall vertices on their spheres, and coarse against
  finest vertices.
- `freeslip.py ref pc [cell variant]`: rotated free slip, development (and #1438), with the
  hierarchy registered by hand (`pc custom`) or not.
- `ckpt1438.py variant write|read DIR`: write_checkpoint, then `Mesh(file)` in a fresh process.
