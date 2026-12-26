# #1461: Stokes built-in defaults against tolerance = 1e-4 set explicitly

The constructor runs the pressure sub-solve at rtol = tolerance (1e-4) and the velocity
sub-solve at 0.1 x tolerance; setting `tolerance = 1e-4` derives 0.1 x and 0.033 x.
`bench1461.py -uw_case NAME` (box, annulus, box3d, penalty, rotated, viscoelastic,
free_surface) solves each case both ways and at 1e-10 for the truth, printing markers
through PETSc around every solve; `parse.py LOG` counts the sub-solve applications,
their iterations and those stopped at the 200 cap from the converged_reason lines.
`logs/` holds the raw output; the summaries are `parse.py` over them.
