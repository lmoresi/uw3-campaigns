# UNFILED 158: "the label meets itself at a junction" on one straight trace

Fixture: the slab workbench annulus (99,328 cells, 10 km focus box), a straight fault from a
27.5 km split top dipping 20 degrees to 400 km, rungs S = 10 km, the driver's attempt 0
(`FaultNetwork(...).build(realisation="split", mesher="ladder", seams="gather")`). Serial, on
the placement PR tree d53d17c5. The placement succeeds; fault_mg's replay of the trace on add-on
level 0 (`split_tail_levels` -> `add_fault(level, [("F0", trace)], partition=False,
on_shared="note")`) is refused with the junction message, and the level stays welded.

    python junction_on_straight_trace.py -uw_dip 20 -uw_spacing 0 -uw_top 27.5

The probe wraps `fault_split._fault_chain` and prints every vertex with more than two labelled
edges (`logs/top27.5.log`):

- 6 such vertices, 266-276 km deep, all within 6e-13 km of the trace.
- Their labelled neighbours are 10 and 20 km away: the trace is sampled at S = 10 km, about half
  the add-on level's cell, so the pull moves several vertices of one coarse cell onto the line.
- 4 cells (42291, 42292, 42293, 42295) have all three vertices on the line: area / longest
  edge^2 = 6.9e-16 to 1.6e-14. The cut labels an edge whose two ends and midpoint lie on the
  line (`_label_cut_edges`' chord rule), so a flat cell labels all three of its edges, and the
  middle vertex meets three or four.

The 37.5 km top (`logs/top37.5.log`) gives 8 such vertices at 266-280 km, with the same four
area ratios: the flat cells sit where the line crosses the same coarse cells, whatever the top.

So the junction is not in the trace; it is the flat cells the replay's pull makes on a level
coarser than the trace's sampling.

On the labels70-22 branch (not in this tree) the cut labels only edges between consecutive
arc-length parameters and refuses a cell below 1e-9 of its longest edge squared, so this replay
would be refused as a flat cell instead: the level still stays welded, with a truer message.
The fix belongs in the replay: give `add_fault` on a coarser level the trace resampled at that
level's spacing (tips and turns kept), not the finest level's samples.

Likely the same root as UNFILED 159 ("snapping inverted N cells; snap_frac=0.1" at the other
15 tops of the same arm): a trace sampled at half the level's cell, pulled onto it.

Underworld development team with AI support from Claude Code
