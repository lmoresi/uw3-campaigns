**Parallel review (np 2/3) of d490686f — ready to merge on green from this review.**

Python only, so run as an overlay on a build of development 026a3ac8's compiled sources; development 026a3ac8 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- A user expression named `t` and one named `\varepsilon` are refused on every rank, with the same message, at np 2 and np 3. The model time is unchanged (0.0 before and after). A user-to-user re-registration still returns the same object with its new value.
- On development both names are accepted and the model time becomes 3.0.
- `tests/test_1407` (under mpirun): 5/5 at np 2 and np 3. Development: 3 failed, 2 passed, at np 2.
- The four renamed units test files (`test_0741`, `test_0750`, `test_0751`, `test_0752`) pass under mpirun at np 2.
