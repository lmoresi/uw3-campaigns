**Parallel review (np 1/2/3/4) of 989bdb32 — ready to merge on green from this review.**

Python only, so run as an overlay on a build of development 026a3ac8's compiled sources; development 026a3ac8 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- The pinned velocity rows for exact rotation modes are the same on every rank. Recorded on every call of `_exact_mode_velocity_pins` and gathered: global row 151 at np 1, 67 at np 2, 61 at np 3 and 58 at np 4. The index follows the partition's numbering; within each np, every rank holds the same row on every call.
- Adjoint: the gradient is -1.129627754e-06 at np 1, 2, 3 and 4, the same on every rank. The PR's finite-difference comparison passes at every np.
- `tests/test_0022_rotated_direct_lu_exact_modes.py` (under mpirun): 2/2 at np 2, 3 and 4. Development fails 2/2 at np 2.
- Rotated parallel and adjoint files at np 2, 3 and 4, on the head and on development, all pass with the same counts: `test_1088` (13), `test_1156` (5), `test_0022_rotated_adjoint` (7), `test_0022_rotated_adjoint_shell` (4).
