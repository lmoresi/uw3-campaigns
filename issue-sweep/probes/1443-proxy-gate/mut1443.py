"""pytest plugin: mutants of #1443's gate, chosen by the MUT environment variable.
M1 no gate; M2 the widened retry ungated; M3 the widened retry never recovers a gated
row (all gated rows take inverse distance); M6 gated rows zeroed but not flagged."""
import os
import numpy as np
from underworld3.utilities import rbf_stencil

_orig = rbf_stencil.linear_exact_weights
MUT = os.environ.get("MUT", "")


def _wide(nc):
    dim = nc.shape[-1]
    return nc.shape[1] > 2 * (dim + 1)


def mutant(target_coords, neighbour_coords, amplification_limit=None):
    lim = amplification_limit
    if MUT == "M1":
        lim = None
    elif MUT == "M2" and _wide(neighbour_coords):
        lim = None
    elif MUT == "M3" and _wide(neighbour_coords) and lim is not None:
        lim = 0.0
    elif MUT == "M6" and lim is not None:
        w, d = _orig(target_coords, neighbour_coords, None)
        amp = ~d & (np.abs(w).sum(axis=1) > lim)
        w[amp] = 0.0
        return w, d
    return _orig(target_coords, neighbour_coords, lim)


if MUT:
    rbf_stencil.linear_exact_weights = mutant
    print(f"[mut1443] mutant {MUT} active")
