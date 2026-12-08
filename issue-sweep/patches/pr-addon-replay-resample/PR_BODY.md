The fault replay on a coarser add-on level cuts the trace resampled at that level's cell size

## What was wrong
`fault_mg.split_tail_levels` replays the finest mesh's faults on each add-on multigrid level with
`add_fault`, and leaves a level welded when the replay is refused. In 2-D, `add_fault` pulls a
vertex onto every sample of the trace. The finest level's trace is sampled at about the finest
cell, so on a coarser level two or three vertices of one cell were pulled onto the line. The cell
went flat, or the cut's snapping inverted cells, and the level stayed welded for a fault that is
one straight segment.

Before the cut checked its cells, a flat cell had all three of its edges on the line, so all three
were labelled, and the replay was refused as "the label meets itself at a junction". On a slab
model's annulus (a straight fault dipping 20 degrees, sampled at 10 km, a coarse add-on level of
about 20 km) four coarse cells 266-280 km deep went flat, with area / longest edge squared
between 7e-16 and 1.6e-14, and six to eight vertices met three or four labelled edges.

## What changes
The replay hands `add_fault` each 2-D trace resampled for the level (`_resample_for_level`).
Every piece between kept points (the tips, and the turns of more than 45 degrees that
`add_fault` keeps a vertex on) gets `floor(L / h)` equal steps along its arc length `L`, at least
one. `h` is the level's cell size along the piece: the median over the piece's samples of
`_base_cell_size`, the median length of the six level edges nearest each sample. So no two samples
are closer than the level's cell. The kept points are the trace's own, exactly, and every new
sample lies on the trace. A piece sampled no finer than the level is left as it is, so a trace no
finer than the level is handed on unchanged. The cell size is collective, so it is taken on every
rank before the replay's own error handling. 3-D sheets are unchanged.

## Measured
- **Unstructured box, cells of 0.1, straight traces at 5, 10, 15 and 20 degrees sampled at half a
  cell (8 traces):** before, 6 left the level welded (3 flat-cell refusals, 3 snapping
  inversions). After, none.
- **Sampling, same box (30 traces at 0-45 degrees):** at one cell every trace places; at 0.75 of a
  cell 4 are still refused. Hence `floor`, which never samples closer than one cell.
- **Slab model annulus, dip 20, 10 km samples, tops 35-65 km (13 faults):** the add-on level stays
  welded either way. Before, 11 were snapping inversions and 1 a flat-cell refusal, and 1 was
  split. After, all 13 are snapping inversions of 1-3 cells.

## Known, not changed
- **On a coarse level, at a shallow dip, the cut's snapping can still invert cells.** It does so
  on the slab model's dip-20 faults above, whose add-on level stays welded. That is the snapping of
  `cut_along_lines` (`snap_frac` 0.1) on the coarse level, a separate cause, and this PR does not
  change it. This PR does not un-weld those levels.
- A trace whose turns are closer together than the level's cell is still sampled finer than the
  level there, since turns are kept. Control points that share a vertex are recorded on the level
  (`on_shared="note"`), as before.

## Tolerances and coordinate matches
- Turn: more than 45 degrees (`add_fault`'s own `_TURN_DEG`).
- Cell size: the median of the six nearest edges (`add_fault`'s own `_base_cell_size`).
- Tips and turns are copied exactly, not matched.
- No coordinate matches.

## Tests
- **test_0913** (tier B, written first):
  - the eight box traces above, each through `split_tail_levels`: the level comes back split, with
    no "could not be carried" warning. 6 of 8 fail before the change;
  - an L-shaped trace at a quarter cell: the resampled trace keeps both tips and the turn exactly,
    has fewer samples, lies on the trace to 1e-12, and no two consecutive samples are closer than
    the level's cell there;
  - a two-point trace, and a trace at two cells, are handed on unchanged.

Serial on macOS, on this branch, 31 fault, conforming-surface, line-cut and fault-split files with
the add-on and multigrid-transfer files: 506 passed. Rebased onto `development` at df079a50, which
holds the cut refusals this builds on (#1345): test_0913, test_0559, test_0897, test_1087, test_1120,
test_1173 and test_1174 give 68 passed. `scripts/check_test_coverage.py` passes.

Underworld development team with AI support from Claude Code
