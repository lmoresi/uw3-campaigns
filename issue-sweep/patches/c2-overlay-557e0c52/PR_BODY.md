2-D fault placement near a domain wall: bands a few cells below the wall are placed, and the remaining refusals give their numbers

## Why
A slab model places its split fault from a top at a chosen depth. With 10 km rungs, every top from 20 to about 33 km was refused, and with 17 km rungs every top from about 33 to 52 km. The refusal read "the ribbon's cavity reached the domain wall; the volume must be interior, with clearance to spare". Such a band is several cells below the surface, so it is neither an outcrop nor clear of the wall by the carve's reach, and no rule placed it. This series places it, and it tightens the refusals that remain so that none of them hangs gmsh.

The series was reviewed commit by commit, row by row. This PR carries it as one unit, merged with current `development` (no conflicts; the merge touches no file of the series).

## What changes, in order
1. **Wall refusals give their numbers.** `place_fault_ribbon_2d` / `place_thin_volume` (2-D) and `place_sheet` (3-D) said only that the cavity reached the wall. They now give the wall vertex touched, the cavity's reach from the band, the nearest wall vertex's distance, the carve's two terms (clearance x h and 0.6 x width or cell diameter), the move that would clear the wall, and the lever, chosen by whichever term governs. When moving away from one wall would carry the cavity onto the other, the ribbon message says to narrow the band first. The 3-D sheet keeps this message; the 2-D one is replaced by item 2.
2. **An interior band whose cavity runs along the wall is placed.** The wall's vertices are already protected from the carve, so the cavity can run along the wall, keeping its edges and their labels. The refusal now applies only when the gap between the band's skin and the wall is below 0.3 of the wall's cells there (`_MIN_WALL_GAP_CELLS`). Below that, the cells filled in between are slivers: about 22 degrees at 0.3 cells, 1 degree at 0.01. The message gives the gap in cells and in mesh units and both ways out: move the band further from the wall, or closer, so that it outcrops. h is the mean length of the true boundary edges at the nearest wall vertex. The decision is made by the rank that holds the cavity and agreed through the placement's failure gather, so every rank refuses or places alike.
3. **A straight run of a fill ring is not a crossing of the ring with itself.** A ladder rail runs through collinear points. Two of its edges had orientations of 0 and 5e-20 against each other, and the sign test read that as a crossing. An orientation within 1e-12 of the product of the two edges' lengths is now zero. An outcropping band at a 15 degree dip was refused for this at 5 of 6 depths.
4. **A ribbon whose trace ends on a curved wall is assembled.** The assembly's area check compared against the CAD area to 1e-9, and a wall vertex 4.6e-9 off the CAD's broke it. A missing or doubled cell is now refused exactly: a ladder assembly has no holes, so V - E + F must equal its number of pieces, and no edge may border more than two triangles. The area comparison stays as a backstop, at the perimeter times 1e-8 of the diameter.
5. **An outcrop beside a second wall is placed, and outcrop slivers are warned of.** A band outcropping through one wall next to a corner, whose cavity also reaches the other wall, was refused ("only a one-band outcrop is built"). It is now placed under the gap rule of item 2. Where an outcropping band meets the wall, a cell's smallest angle depends on where the band crosses relative to the wall's vertices. `place_fault_ribbon_2d` warns below 5 degrees (reduced over the ranks, printed once) and records `info['outcrop_min_angle']`. A refused fill's debug dump is written only into a directory named by `UW_PLACE_FILL_DUMP`, never the working directory.
6. **A fill ring that crosses the band's skin, or touches itself, is refused before meshing.** On the seam-conforming path at np 3, one rank's ring held a 5.4-cell connector across the band's tip, and gmsh spun on it while the other ranks waited. A ring with a vertex on one of its own edges (a touch, not a crossing) also spun gmsh, and no gmsh option turns that into an error. Before every 2-D fill the ring is now tested against the skin and against itself, and the seam-conforming loop builder refuses a connector that would cut the band. Every refusal on that path starts "seam-conforming path:".

`docs/developer/guides/faults-in-convection.md` gains a section on a band near the surface: the gap rule, the outcrop warning, and the cap. The design note `fault-parallel-placement-2026-09.md` says where the dump goes.

## Measured on the slab model's own mesh and call
The model's focused annulus has 99,328 cells and a 10 km box. Straight faults from split tops at 20-65 km in 2.5 km steps, at dips of 20, 30 and 45 degrees and rung spacings of 16.99 km and 10 km. `FaultNetwork(...).build(realisation="split", mesher="ladder", seams="gather")` with the model's four attempts (margin rings, clearance, width) = (1, 0.7, W), (1, 0.7, 1.25 W), (2, 0.7, W), (1, 0.7, 1.5 W). One rank.

| dip | rung spacing | tops refused, `development` before this PR | tops refused, this PR |
|---|---|---|---|
| 20 | 16.99 km | 32.5-50 km (8) | none |
| 20 | 10 km | 20-32.5 km (6) | none |
| 30 | 16.99 km | 32.5-52.5 km (9) | none |
| 30 | 10 km | 20-32.5 km (6) | none |
| 45 | 16.99 km | 37.5-52.5 km (7) | none |
| 45 | 10 km | 22.5-32.5 km (5) | none |

Before this PR, 41 of 114 tops were refused. With it, none are. Four first attempts, at tops of 22.5 and 25 km with 16.99 km rungs, are refused by the gap rule at gaps of 0.05, 0.09, 0.17 and 0.30 (just under the floor) wall cells. The model's widened second attempt places each of them.

## Tolerances and thresholds
- 0.3 wall cells (`_MIN_WALL_GAP_CELLS`): from the measured smallest angle against the gap (annulus, dip 30, h = 0.025): 1.0 degree at 0.01 h, 8.5 at 0.11 h, 15.7 at 0.21 h, 22.5 at 0.31 h, and as a deep placement (about 38) from about 0.5 h on.
- Orientation zero band: 1e-12 of the product of the edge lengths. A bowtie 1e-7 across and two unit edges crossing at 1e-8 rad still count as crossings.
- Self-touch: a vertex within 1e-9 of the local edge length of a non-adjacent edge. Rings of placements that complete come no closer than 1.8e-2.
- `_inside_polygon`'s on-edge band: 1e-12 of the polygon's diameter.
- Area backstop: the perimeter times 1e-8 of the assembly's diameter. The wall's excess is 1.7e-10, against an allowance of 1.0e-9.
- Outcrop warning: 5 degrees.
- No coordinate matches.

## Known limits
- **The seam-conforming path (`seams="conform"`) still refuses a cavity along the wall**, now through the failure gather with a message naming `seams="gather"` (the default), which places it. At np 1 a seam-conforming call takes the gathered route, so on that path the outcome depends on the rank count.
- **The gathered path refuses a cavity ring that still holds a vertex shared with another rank**, rather than measuring part of it. By design the gather covers the ring, and in 144 placements at 2-3 ranks no ring held one.
- **The gap rule refuses below 0.3 wall cells.** A caller that wants the band placed moves it, or retries wider, as the slab model does.
- **Not changed:** the 3-D thin volume's own wall refusal text; #1172 (a low-angle outcrop refused as "not rank-local" in parallel), which stays open; #555 (outcrop on curved walls described by axis and value).
- **Not addressed:** a band that leaves the domain and re-enters it is still refused, not placed as two bands.
- **The placed mesh can depend on the rank count away from the fault.** On the slab model's annulus (dip 30, 16.99 km rungs, a 40 km top, and a second, curved slab trace), the mesh placed at np 2 differs from the one placed at np 1 and np 3, which agree. Seven vertices sit 0.001-1.11 km apart, about 100 km from the fault, in the rebuilt add-on region. Cell and vertex counts agree, and a Poisson solve's integral agrees to 1.4e-8. Tops of 24 and 25 km are identical at np 1, 2 and 3. This is on `development` already: where `development` places a band too (dip 30, a 55 km top at 16.99 km rungs and a 40 km top at 10 km rungs), the meshes placed with and without this series are byte-identical at np 1, 2 and 3, and at 55 km np 3 gives 98,696 cells against 98,698 at np 1 and 2 on both. The partition-dependent step will be found separately.

## Tests
Each shown to fail before its change; all tier B:
- **test_0865**: its fixture (a gap of 0.67 wall cells) is now placed, and the wall keeps its labels.
- **test_0868**: the sheet wall refusal's numbers, asserted as relations.
- **test_0904** and **tests/parallel/test_0904** (np 2-3): the interior gap rule, the wall labels, the box corner, the gate, and agreement across ranks.
- **test_0905**: collinear runs; seeded random rails.
- **test_0906**: assembly on a curved wall; missing and doubled cells.
- **test_0907** and **tests/parallel/test_0907** (np 3): the corner outcrop and the sliver warning.
- **test_0909**: the ring against the skin, the self-touch, and the connector.

`ptest_0855`'s collective refusal case now ends 0.11 wall cells short, because the old geometry (0.4 cells) is placed by design.

Both parallel tests are added to `scripts/test.sh`. `scripts/check_test_coverage.py` passes.

On this merge, on one rank, the 30 test files that call the placement (`place_thin_volume`, `place_fault_ribbon_2d`, `place_sheet`, `FaultNetwork`) give 233 passed and 1 skipped (test_0853's repair case, which skips when the fill leaves no thin cell). On a Linux server under the MPI supervisor, at np 2 and 3: ptest_0855 (9 of 9), tests/parallel/test_0904 (4 of 4) and tests/parallel/test_0907 (1 of 1) pass on every rank, with no hang. At np 2 and 3 the slab model's tops (dip 30, 16.99 km rungs, 22.5-52.5 km) and a 24 km top at 10 km rungs (dips 20, 30, 45) place, and place alike at both counts.

Underworld development team with AI support from Claude Code
